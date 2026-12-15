"""Actual forward instrument/quote observations, never historical backfilled facts."""
from datetime import datetime, timezone
import hashlib
import re

from .broker import BrokerError
from .ledger import account_key, encoded

# Deliberately excludes live bid/ask/time, volumes, session counters and Market Watch visibility.
SPEC_FIELDS = ('name', 'path', 'description', 'currency_base', 'currency_profit', 'currency_margin',
    'trade_mode', 'trade_calc_mode', 'trade_exemode', 'filling_mode', 'order_mode', 'chart_mode',
    'digits', 'point', 'trade_tick_size', 'trade_tick_value', 'trade_tick_value_profit',
    'trade_tick_value_loss', 'trade_contract_size', 'trade_stops_level', 'trade_freeze_level',
    'volume_min', 'volume_max', 'volume_step', 'volume_limit', 'margin_initial', 'margin_maintenance',
    'swap_mode', 'swap_long', 'swap_short', 'swap_rollover3days', 'start_time', 'expiration_time')


class MarketRecorder:
    def __init__(self, broker, store):
        self.broker, self.store = broker, store

    def capture(self):
        a = self.broker.account()
        key = account_key(a.login, a.server)
        if self.store.get('ledger_account_key') != key:
            raise BrokerError('A current account-bound ledger observation is required first')
        symbols = self.broker.api.symbols_get()
        if symbols is None:
            raise BrokerError('Instrument universe unavailable')
        pattern = re.compile(r'\b(?:crypto(?:currency|currencies)?|cryptos)\b', re.I)
        now = datetime.now(timezone.utc).isoformat()
        observed = []
        for symbol in symbols:
            if not pattern.search(f'{symbol.path or ""} {symbol.description or ""}'):
                continue
            spec = {k: getattr(symbol, k, None) for k in SPEC_FIELDS}
            payload = encoded(spec)
            fingerprint = hashlib.sha256(payload.encode()).hexdigest()
            quote = None
            status = 'not_full_trading_mode'
            if symbol.trade_mode == self.broker.api.SYMBOL_TRADE_MODE_FULL:
                if not self.broker.api.symbol_select(symbol.name, True):
                    status = 'selection_failed'
                else:
                    try:
                        quote = self.broker.quote(symbol.name)
                        status = 'fresh_quote_session_unverified'
                    except BrokerError:
                        status = 'missing_invalid_or_stale_quote'
            observed.append((symbol.name, fingerprint, payload, quote, status))
        final = self.broker.account()
        if (a.login, a.server) != (final.login, final.server):
            raise BrokerError('Account changed during market observation')
        now = datetime.now(timezone.utc).isoformat()
        with self.store.db as db:
            previous = {r[0]: (r[1], bool(r[2])) for r in db.execute('SELECT symbol,fingerprint,active FROM instruments_current WHERE account_key=?', (key,))}
            db.execute('UPDATE instruments_current SET active=0 WHERE account_key=?', (key,))
            for name, fingerprint, payload, quote, status in observed:
                db.execute('INSERT OR IGNORE INTO instrument_versions VALUES (?,?,?,?,?)', (key, name, fingerprint, now, payload))
                db.execute('INSERT INTO instruments_current VALUES (?,?,?,?,?) ON CONFLICT(account_key,symbol) DO UPDATE SET fingerprint=excluded.fingerprint,active=1,last_observed=excluded.last_observed',
                           (key, name, fingerprint, 1, now))
                db.execute('INSERT INTO quote_observations(account_key,symbol,observed_at,tick_time_msc,bid,ask,status) VALUES (?,?,?,?,?,?,?)',
                    (key, name, now, int(quote.time_msc or quote.time*1000) if quote else None,
                     quote.bid if quote else None, quote.ask if quote else None, status))
            names = {o[0] for o in observed}
            changed = [name for name, fingerprint, *_ in observed if previous.get(name) != (fingerprint, True)]
            missing = [name for name, (_, active) in previous.items() if active and name not in names]
            summary = {'observed_at_utc': now, 'crypto_metadata_candidates': len(observed),
                'fresh_quotes': sum(o[4] == 'fresh_quote_session_unverified' for o in observed),
                'changed_or_added_symbols': changed, 'removed_or_unclassified_symbols': missing,
                'execution_eligible': False, 'provenance': 'CURRENT_FORWARD_OBSERVATION_NOT_HISTORICAL_FACTS'}
            db.execute('INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', ('market_observation', encoded(summary)))
            if changed or missing:
                db.execute('INSERT INTO events(timestamp,kind,payload) VALUES (?,?,?)', (now, 'instrument_universe_changed', encoded(summary)))
        return summary
