"""Deterministic metadata/configuration cases, NOT broker integration or market evidence."""
from contextlib import contextmanager
from dataclasses import replace
import os
import sqlite3
import unittest

from exness_bot.config import MarketSettings, Settings
from exness_bot.markets import classify, exclusion, priority
from exness_bot.market_data import closed_bars
from exness_bot.migrations import MIGRATIONS, migrate, SCHEMA_VERSION


@contextmanager
def environment(**values):
    previous = os.environ.copy()
    try:
        os.environ.clear()
        os.environ.update(values)
        yield
    finally:
        os.environ.clear()
        os.environ.update(previous)


class MarketPolicyChecks(unittest.TestCase):
    def test_forex_is_default_and_independent(self):
        with environment():
            config = Settings.from_env()
        self.assertTrue(config.forex.enabled)
        self.assertFalse(config.crypto.enabled)
        self.assertEqual(config.forex.timeframes, ('D1', 'H4', 'H1', 'M15'))
        self.assertEqual(config.risk_per_trade, .01)
        self.assertNotEqual(config.forex, config.crypto)

    def test_exact_one_percent_is_mandatory(self):
        for risk in (.002, .02, .03, 0, float('nan')):
            with self.subTest(risk=risk), self.assertRaises(ValueError):
                Settings(risk_per_trade=risk)
        with environment(BOT_RISK_PER_TRADE='0.02'), self.assertRaises(ValueError):
            Settings.from_env()

    def test_market_env_and_strict_booleans(self):
        with environment(BOT_CRYPTO_ENABLED='true', BOT_CRYPTO_TIMEFRAMES='H1', BOT_FOREX_EXCLUDED_SYMBOLS='broker-pair'):
            config = Settings.from_env()
        self.assertTrue(config.crypto.enabled)
        self.assertEqual(config.forex.timeframes[0], 'D1')
        self.assertEqual(config.crypto.timeframes, ('H1',))
        with environment(BOT_FOREX_ENABLED='perhaps'), self.assertRaises(ValueError):
            Settings.from_env()
        with environment(BOT_LIVE_TRADING='true'), self.assertRaises(ValueError):
            Settings.from_env()

    def test_names_do_not_determine_market(self):
        self.assertEqual(classify({'name': 'EURUSDm'}).market, 'unknown')
        self.assertEqual(classify({'name': 'arbitrary-suffix', 'path': 'Standard\\Forex_Major',
                                  'currency_base': 'EUR', 'currency_profit': 'USD'}).market, 'forex')

    def test_exotics_supported_without_pair_whitelist(self):
        self.assertEqual(classify({'path': 'FX', 'currency_base': 'USD', 'currency_profit': 'ZAR'}).market, 'forex')

    def test_metals_and_crypto_not_misclassified(self):
        self.assertEqual(classify({'path': 'Forex', 'currency_base': 'XAU', 'currency_profit': 'USD'}).market, 'unknown')
        self.assertEqual(classify({'path': 'Crypto', 'currency_base': 'BTC', 'currency_profit': 'USD'}).market, 'crypto')
        self.assertEqual(classify({'path': 'Forex/Crypto', 'currency_base': 'EUR', 'currency_profit': 'USD'}).market, 'unknown')
        self.assertEqual(classify({'path': 'Forex', 'currency_base': 'USD', 'currency_profit': 'USD'}).market, 'unknown')

    def test_priority_and_policy(self):
        fx = {'name': 'Z', 'path': 'Forex', 'currency_base': 'GBP', 'currency_profit': 'JPY'}
        crypto = {'name': 'A', 'path': 'Crypto'}
        self.assertLess(priority(fx), priority(crypto))
        self.assertIsNone(exclusion(classify(fx), 'Z', Settings()))
        self.assertIn('disabled', exclusion(classify(crypto), 'A', Settings()))
        config = replace(Settings(), forex=MarketSettings(excluded_symbols=('Z',)))
        self.assertIn('excluded', exclusion(classify(fx), 'Z', config))

    def test_schema_three_history_not_relabelled_forex(self):
        db = sqlite3.connect(':memory:')
        try:
            db.executescript('BEGIN;'+MIGRATIONS[1]+MIGRATIONS[2]+MIGRATIONS[3]+'PRAGMA user_version=3;COMMIT;')
            migrate(db)
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
            columns = {r[1]: r[4] for r in db.execute('PRAGMA table_info(instrument_versions)')}
            self.assertEqual(columns['market'], "'legacy_unknown'")
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        finally:
            db.close()

    def test_daily_completion_does_not_assume_utc_midnight(self):
        from datetime import datetime, timezone
        # Clock/shape arithmetic only, not a historical price fixture.
        rows = [dict(time=79200, open=1, high=1, low=1, close=1),
                dict(time=162000, open=1, high=1, low=1, close=1)]  # 23h DST transition.
        result, gaps = closed_bars(rows, 'D1', datetime.fromtimestamp(162001, timezone.utc))
        self.assertEqual(len(result), 1)
        self.assertTrue(gaps)  # Unclassified discontinuity, not automatically an error/closure.
