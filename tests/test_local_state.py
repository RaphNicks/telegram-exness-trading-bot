"""Real local SQLite/filesystem checks only. No broker/Telegram mocks or market fixtures."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from exness_bot.migrations import migrate, SCHEMA_VERSION, MIGRATIONS
from exness_bot.storage import Store
from exness_bot.safety import SafetyGate
from exness_bot.ledger import local_report, recent_deals
from exness_bot.reporting import account_deal_cashflow


class LocalStateChecks(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'state.db'
        self.store = Store(self.path)

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_actual_database_schema_integrity(self):
        self.assertEqual(self.store.db.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
        self.assertEqual(self.store.db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        self.assertEqual(self.store.db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_restart_pauses_and_invalidates_session(self):
        self.store.set('paused', False)
        self.store.set('reconciliation_session_valid', True)
        self.store.close()
        self.store = Store(self.path)
        self.assertTrue(self.store.get('paused'))
        self.assertFalse(self.store.get('reconciliation_session_valid'))

    def test_emergency_persists_on_disk(self):
        SafetyGate(self.store).emergency()
        self.store.close()
        self.store = Store(self.path)
        self.assertTrue(self.store.get('emergency'))
        self.assertTrue(self.store.get('paused'))

    def test_no_execution_unlock(self):
        gate = SafetyGate(self.store)
        self.assertIn('blocked', gate.resume())
        with self.assertRaises(RuntimeError):
            gate.submit()

    def test_unique_reservation_across_real_connections(self):
        self.assertTrue(self.store.reserve_intent('local-idempotency-check', {}))
        second = Store(self.path)
        try:
            self.assertFalse(second.reserve_intent('local-idempotency-check', {}))
        finally:
            second.close()

    def test_backup_is_readable_and_handle_released(self):
        target = Path(self.directory.name) / 'backup.db'
        self.store.backup(target)
        connection = sqlite3.connect(target)
        try:
            self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
        finally:
            connection.close()
        # Windows forbids this when the backup connection still holds the file.
        target.unlink()
        self.assertFalse(target.exists())

    def test_notifications_persist_without_network_delivery(self):
        self.store.notify('local-check', 'Entries blocked.')
        self.store.close()
        self.store = Store(self.path)
        row = self.store.db.execute('SELECT message,delivered_at,attempts FROM notification_outbox').fetchone()
        self.assertEqual(row, ('Entries blocked.', None, 0))

    def test_absent_ledger_not_claimed_zero_performance(self):
        self.assertIsNone(account_deal_cashflow(self.store))
        self.assertEqual(recent_deals(self.store), [])
        report = local_report(self.store)
        self.assertFalse(report['last_observation']['observation_complete'])
        self.assertEqual(report['stored_record_counts'], {})

    def test_nonfinite_state_is_rejected(self):
        with self.assertRaises(ValueError):
            self.store.set('invalid', float('nan'))
        self.assertIsNone(self.store.get('invalid'))

    def test_version_one_database_migrates_without_losing_state(self):
        path = Path(self.directory.name) / 'legacy.db'
        connection = sqlite3.connect(path)
        try:
            connection.executescript('BEGIN;'+MIGRATIONS[1]+'PRAGMA user_version=1;COMMIT;')
            with connection:
                connection.execute('INSERT INTO state VALUES (?,?)', ('emergency', 'true'))
            migrate(connection)
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
            self.assertEqual(connection.execute('SELECT value FROM state WHERE key="emergency"').fetchone()[0], 'true')
            self.assertEqual(connection.execute('PRAGMA foreign_key_check').fetchall(), [])
        finally:
            connection.close()

    def test_version_two_migrates_to_market_tables(self):
        connection = sqlite3.connect(':memory:')
        try:
            connection.executescript('BEGIN;'+MIGRATIONS[1]+MIGRATIONS[2]+'PRAGMA user_version=2;COMMIT;')
            migrate(connection)
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
            tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue({'instrument_versions', 'instruments_current', 'quote_observations'} <= tables)
            self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        finally:
            connection.close()

    def test_newer_schema_is_rejected_without_downgrade(self):
        connection = sqlite3.connect(':memory:')
        try:
            connection.execute('PRAGMA user_version=999')
            with self.assertRaises(RuntimeError):
                migrate(connection)
            self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 999)
        finally:
            connection.close()

    def test_real_cli_startup_and_lock_cleanup(self):
        directory = Path(self.directory.name) / 'cli'
        environment = dict(os.environ, BOT_STATE_DIR=str(directory), BOT_LIVE_TRADING='false')
        result = subprocess.run([sys.executable, '-m', 'exness_bot.cli', 'check'],
                                env=environment, text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['schema'], SCHEMA_VERSION)
        self.assertFalse((directory / 'process.lock').exists())
        self.assertTrue((directory / 'bot.db').exists())


if __name__ == '__main__':
    unittest.main()
