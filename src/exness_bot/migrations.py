"""Ordered SQLite migrations; no broker credentials are stored."""
SCHEMA_VERSION = 4
MIGRATIONS = {
    1: '''
CREATE TABLE events (id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL);
CREATE INDEX events_kind_time ON events(kind, timestamp);
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE intents (id TEXT PRIMARY KEY, status TEXT NOT NULL, payload TEXT NOT NULL);
''',
    2: '''
CREATE TABLE accounts (
    account_key TEXT PRIMARY KEY, login INTEGER NOT NULL, server TEXT NOT NULL,
    currency TEXT NOT NULL, company TEXT NOT NULL, margin_mode INTEGER NOT NULL,
    first_seen TEXT NOT NULL, last_seen TEXT NOT NULL);
CREATE TABLE reconciliation_runs (
    id INTEGER PRIMARY KEY, account_key TEXT NOT NULL REFERENCES accounts(account_key),
    started_at TEXT NOT NULL, finished_at TEXT NOT NULL, status TEXT NOT NULL,
    history_start TEXT NOT NULL, history_end TEXT NOT NULL, summary TEXT NOT NULL);
CREATE INDEX reconciliation_account_time ON reconciliation_runs(account_key, finished_at);
CREATE TABLE account_snapshots (
    run_id INTEGER PRIMARY KEY REFERENCES reconciliation_runs(id), balance REAL NOT NULL,
    equity REAL NOT NULL, margin REAL NOT NULL, free_margin REAL NOT NULL,
    floating_profit REAL NOT NULL);
CREATE TABLE broker_positions (
    account_key TEXT NOT NULL REFERENCES accounts(account_key), ticket INTEGER NOT NULL,
    identifier INTEGER NOT NULL, symbol TEXT NOT NULL, ownership TEXT NOT NULL,
    status TEXT NOT NULL, last_seen_run INTEGER NOT NULL REFERENCES reconciliation_runs(id),
    payload TEXT NOT NULL, PRIMARY KEY(account_key,ticket));
CREATE INDEX positions_identifier ON broker_positions(account_key,identifier);
CREATE TABLE broker_orders (
    account_key TEXT NOT NULL REFERENCES accounts(account_key), ticket INTEGER NOT NULL,
    symbol TEXT NOT NULL, ownership TEXT NOT NULL, status TEXT NOT NULL,
    last_seen_run INTEGER NOT NULL REFERENCES reconciliation_runs(id), payload TEXT NOT NULL,
    PRIMARY KEY(account_key,ticket));
CREATE TABLE broker_deals (
    account_key TEXT NOT NULL REFERENCES accounts(account_key), ticket INTEGER NOT NULL,
    position_id INTEGER NOT NULL, order_ticket INTEGER NOT NULL, symbol TEXT NOT NULL,
    time_msc INTEGER NOT NULL, ownership TEXT NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY(account_key,ticket));
CREATE INDEX deals_position_time ON broker_deals(account_key,position_id,time_msc);
CREATE TABLE broker_order_history (
    account_key TEXT NOT NULL REFERENCES accounts(account_key), ticket INTEGER NOT NULL,
    payload TEXT NOT NULL, PRIMARY KEY(account_key,ticket));
CREATE TABLE reconciliation_issues (
    id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES reconciliation_runs(id),
    code TEXT NOT NULL, details TEXT NOT NULL);
CREATE TABLE daily_equity_observations (
    account_key TEXT NOT NULL REFERENCES accounts(account_key), utc_day TEXT NOT NULL,
    observed_at TEXT NOT NULL, equity REAL NOT NULL, origin TEXT NOT NULL,
    loss_latched INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(account_key,utc_day));
CREATE TABLE ledger_checkpoints (
    account_key TEXT PRIMARY KEY REFERENCES accounts(account_key), history_through TEXT NOT NULL);
CREATE TABLE notification_outbox (
    id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, kind TEXT NOT NULL,
    message TEXT NOT NULL, delivered_at TEXT, attempts INTEGER NOT NULL DEFAULT 0);
CREATE INDEX outbox_pending ON notification_outbox(delivered_at,id);
CREATE TABLE execution_intents (
    id TEXT PRIMARY KEY, account_key TEXT NOT NULL REFERENCES accounts(account_key),
    signal_key TEXT NOT NULL, created_at TEXT NOT NULL, status TEXT NOT NULL,
    payload TEXT NOT NULL, UNIQUE(account_key,signal_key));
''',

    3: """
CREATE TABLE instrument_versions (
    account_key TEXT NOT NULL REFERENCES accounts(account_key), symbol TEXT NOT NULL,
    fingerprint TEXT NOT NULL, first_observed TEXT NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY(account_key,symbol,fingerprint));
CREATE TABLE instruments_current (
    account_key TEXT NOT NULL REFERENCES accounts(account_key), symbol TEXT NOT NULL,
    fingerprint TEXT NOT NULL, active INTEGER NOT NULL, last_observed TEXT NOT NULL,
    PRIMARY KEY(account_key,symbol));
CREATE TABLE quote_observations (
    id INTEGER PRIMARY KEY, account_key TEXT NOT NULL REFERENCES accounts(account_key),
    symbol TEXT NOT NULL, observed_at TEXT NOT NULL, tick_time_msc INTEGER,
    bid REAL, ask REAL, status TEXT NOT NULL);
CREATE INDEX quote_symbol_time ON quote_observations(account_key,symbol,observed_at);
""",
    4: """
ALTER TABLE instrument_versions ADD COLUMN market TEXT NOT NULL DEFAULT 'legacy_unknown';
ALTER TABLE instruments_current ADD COLUMN market TEXT NOT NULL DEFAULT 'legacy_unknown';
ALTER TABLE instruments_current ADD COLUMN enabled INTEGER NOT NULL DEFAULT 0;
ALTER TABLE quote_observations ADD COLUMN market TEXT NOT NULL DEFAULT 'legacy_unknown';
CREATE TABLE symbol_discovery (
    account_key TEXT NOT NULL REFERENCES accounts(account_key), symbol TEXT NOT NULL,
    market TEXT NOT NULL, observed_at TEXT NOT NULL, reason TEXT NOT NULL,
    data_candidate INTEGER NOT NULL, PRIMARY KEY(account_key,symbol));
""",
}


def migrate(connection):
    version = connection.execute('PRAGMA user_version').fetchone()[0]
    if version < 0 or version > SCHEMA_VERSION:
        raise RuntimeError('Unsupported database schema; do not downgrade this database')
    for number in range(version+1, SCHEMA_VERSION+1):
        try:
            connection.executescript('BEGIN IMMEDIATE;\n' + MIGRATIONS[number] +
                                     f'\nPRAGMA user_version={number};\nCOMMIT;')
        except Exception:
            if connection.in_transaction:
                connection.rollback()
            raise
