import tempfile
import time
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from exness_bot.config import Settings
from exness_bot.storage import Store
from exness_bot.safety import SafetyGate
from exness_bot.risk import RiskInput, RiskRejected, size_position
from exness_bot.broker import MT5Broker, BrokerError
from exness_bot.market_data import closed_bars
from exness_bot.telegram import Controller, TelegramAPI


class RiskTests(unittest.TestCase):
    def setUp(self):
        self.s = Settings()
        # Synthetic fixture only. Not broker data or performance evidence.
        self.x = RiskInput(10000, 10000, 0, 0, 0, 100, 100.1, 1,
                           100.1, 90.1, 'buy', .1, 1, .01, 100, .01, 1, 10000, 100)

    def test_sizing(self):
        self.assertEqual(size_position(self.x, self.s), 1)

    def test_rejections(self):
        cases = [dict(ask=110), dict(quote_age=16), dict(quote_age=-1),
                 dict(equity=9700), dict(open_risk=300), dict(position_count=3),
                 dict(symbol_positions=1), dict(stop=101), dict(stop=0),
                 dict(tick_value_loss=0), dict(free_margin=1), dict(equity=float('nan')),
                 dict(minimum_stop_distance=20), dict(volume_min=2)]
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(RiskRejected):
                size_position(replace(self.x, **changes), self.s)

    def test_costs_reduce_size(self):
        self.assertLess(size_position(replace(self.x, commission_per_lot=10, slippage_distance=1), self.s), 1)

    def test_fractional_steps_round_down(self):
        self.assertEqual(size_position(replace(self.x, volume_step=.3), self.s), .9)

    def test_aggregate_remaining_budget(self):
        self.assertEqual(size_position(replace(self.x, open_risk=250), self.s), .5)

    def test_sell(self):
        self.assertEqual(size_position(replace(self.x, side='sell', stop=110.1), self.s), 1)

    def test_config_validation(self):
        for kwargs in [dict(risk_per_trade=.1), dict(max_positions=4), dict(max_quote_age=float('nan'))]:
            with self.assertRaises(ValueError):
                Settings(**kwargs)
        with patch.dict('os.environ', {'BOT_LIVE_TRADING': 'true'}), self.assertRaises(ValueError):
            Settings.from_env()


class StateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'state.db'
        self.store = Store(self.path)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_duplicate_survives_restart(self):
        self.assertTrue(self.store.reserve_intent('signal-1', {}))
        self.store.close()
        self.store = Store(self.path)
        self.assertFalse(self.store.reserve_intent('signal-1', {}))

    def test_restart_paused_emergency_persistent(self):
        gate = SafetyGate(self.store)
        gate.emergency()
        self.store.set('paused', False)
        self.store.close()
        self.store = Store(self.path)
        self.assertTrue(self.store.get('paused'))
        self.assertTrue(self.store.get('emergency'))

    def test_no_execution_bypass(self):
        gate = SafetyGate(self.store)
        self.assertIn('blocked', gate.resume())
        with self.assertRaises(RuntimeError):
            gate.submit()

    def test_backup(self):
        target = Path(self.temp.name) / 'backup.db'
        self.store.backup(target)
        self.assertTrue(target.exists())

    def test_backup_connection_closed(self):
        target = Mock()
        with patch("exness_bot.storage.sqlite3.connect", return_value=target):
            # Mock source avoids passing a mock into the C SQLite backup API.
            original = self.store.db
            self.store.db = Mock()
            try:
                self.store.backup("unused.db")
                target.close.assert_called_once()
            finally:
                self.store.db = original

    def test_telegram_authorization(self):
        c = Controller(Settings(owner_id=42), self.store, SafetyGate(self.store))
        def update(user, chat=42, kind='private', text='/status'):
            return {'message': {'from': {'id': user}, 'chat': {'id': chat, 'type': kind}, 'text': text}}
        for bad in (update(43), update(42, -1, 'group'), {}, update(42, 43)):
            self.assertIsNone(c.handle(bad))
        self.assertIn('BLOCKED', c.handle(update(42)))
        self.assertIn('EMERGENCY', c.handle(update(42, text='/emergency')))
        self.assertTrue(self.store.get('emergency'))
        self.assertIn('disabled', c.handle(update(42, text='/closeall')))

    def test_all_commands_have_safe_response(self):
        c = Controller(Settings(owner_id=42), self.store, SafetyGate(self.store))
        from exness_bot.telegram import COMMANDS
        for command in COMMANDS.split():
            reply = c.handle({'message': {'from': {'id': 42}, 'chat': {'id': 42, 'type': 'private'}, 'text': command}})
            self.assertIsInstance(reply, str)


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api.ACCOUNT_TRADE_MODE_DEMO = 0
        self.api.SYMBOL_TRADE_MODE_FULL = 4
        self.api.account_info.return_value = NS(trade_mode=0, login=123, server='demo', company='Exness', trade_allowed=True, trade_expert=True)
        self.api.terminal_info.return_value = NS(connected=True)
        self.api.symbol_info_tick.return_value = NS(bid=100, ask=100.1, time=time.time())
        self.b = MT5Broker(self.api, Settings(expected_login=123, expected_server='demo'))

    def test_connect_demo(self):
        self.assertEqual(self.b.connect().login, 123)

    def test_live_and_wrong_identity_rejected(self):
        for changes in ({'trade_mode': 2}, {'login': 124}, {'server': 'other'}, {'trade_allowed': False}, {'company': 'Other'}):
            a = self.api.account_info.return_value
            old = vars(a).copy()
            vars(a).update(changes)
            with self.assertRaises(BrokerError):
                self.b.connect()
            vars(a).update(old)

    def test_disconnected(self):
        self.api.terminal_info.return_value.connected = False
        with self.assertRaises(BrokerError):
            self.b.account()

    def test_quote_stale(self):
        self.api.symbol_info_tick.return_value.time -= 100
        with self.assertRaises(BrokerError):
            self.b.quote('any')

    def test_discovery_no_symbol_name_assumptions(self):
        base = dict(path='Crypto', description='cryptocurrency', trade_mode=4,
                    volume_min=.01, volume_max=10, volume_step=.01,
                    trade_tick_size=.1, trade_contract_size=1)
        self.api.symbols_get.return_value = [NS(name='UNUSUALsuffix', **base),
            NS(name='BTCUSD', **dict(base, path='Other', description='unknown')),
            NS(name='disabled', **dict(base, trade_mode=0))]
        r = self.b.discover()
        self.assertIn('session not verified', r[0].reason)
        self.assertIn('Unclassified', r[1].reason)
        self.assertIn('Not fully tradable', r[2].reason)
        self.assertFalse(any(x.eligible for x in r))

    def test_position_ownership(self):
        self.api.positions_get.return_value = [NS(magic=self.b.settings.magic, comment='TEB:1'),
            NS(magic=0, comment='manual'), NS(magic=self.b.settings.magic, comment='other')]
        self.assertEqual(len(self.b.positions()), 1)

    def test_unknown_positions_not_empty(self):
        self.api.positions_get.return_value = None
        with self.assertRaises(BrokerError):
            self.b.positions()


class DataTests(unittest.TestCase):
    def row(self, timestamp):
        return dict(time=timestamp, open=10, high=12, low=9, close=11)

    def test_incomplete_candle(self):
        result, gaps = closed_bars([self.row(0), self.row(300)], 'M5', datetime.fromtimestamp(400, timezone.utc))
        self.assertEqual(len(result), 1)
        self.assertEqual(gaps, [])

    def test_gap_not_filled(self):
        rows, gaps = closed_bars([self.row(0), self.row(600)], 'M5')
        self.assertEqual(len(rows), 2)
        self.assertEqual(gaps, [(0, 600)])

    def test_bad_or_duplicate_data(self):
        for rows in ([self.row(0), self.row(0)], [dict(self.row(0), high=1)]):
            with self.assertRaises(ValueError):
                closed_bars(rows, 'M5')

    def test_token_not_in_transport_error(self):
        import urllib.error
        with patch('urllib.request.urlopen', side_effect=urllib.error.URLError('secret-token')):
            with self.assertRaises(RuntimeError) as e:
                TelegramAPI('secret-token').call('getMe')
        self.assertNotIn('secret-token', str(e.exception))
