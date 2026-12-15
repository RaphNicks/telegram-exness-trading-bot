"""Actual forward instrument/quote observations, never historical backfilled facts."""
from datetime import datetime, timezone
import hashlib
import json

from .broker import BrokerError
from .ledger import account_key, encoded
from .markets import classify, exclusion, priority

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
        observed, decisions = [], []
        for symbol in sorted(symbols, key=lambda item: priority(item._asdict())):
            category = classify(symbol._asdict())
            status = exclusion(category, symbol.name, self.broker.settings)
            quote = None
            candidate = False
            if status is None:
                if symbol.trade_mode != self.broker.api.SYMBOL_TRADE_MODE_FULL:
                    status = 'not_full_trading_mode'
                elif not self.broker.api.symbol_select(symbol.name, True):
                    status = 'selection_failed'
                else:
                    try:
                        quote = self.broker.quote(symbol.name)
                        ceiling = getattr(self.broker.settings, category.market).max_spread_fraction
                        candidate = (quote.ask-quote.bid)/quote.bid <= ceiling
                        status = 'fresh_quote_session_unverified' if candidate else 'market_spread_ceiling_exceeded'
                    except BrokerError:
                        status = 'missing_invalid_or_stale_quote'
            decisions.append((symbol.name, category.market, status, candidate))
            if category.market == 'unknown':
                continue
            spec = {k: getattr(symbol, k, None) for k in SPEC_FIELDS}
            payload = encoded(spec)
            fingerprint = hashlib.sha256(payload.encode()).hexdigest()
            observed.append((symbol.name, fingerprint, payload, quote, status, category.market, candidate))
        final = self.broker.account()
        if (a.login, a.server) != (final.login, final.server):
            raise BrokerError('Account changed during market observation')
        now = datetime.now(timezone.utc).isoformat()
        with self.store.db as db:
            previous = {r[0]: (r[1], bool(r[2])) for r in db.execute('SELECT symbol,fingerprint,active FROM instruments_current WHERE account_key=?', (key,))}
            db.execute('UPDATE instruments_current SET active=0 WHERE account_key=?', (key,))
            for name, fingerprint, payload, quote, status, market, candidate in observed:
                db.execute('INSERT OR IGNORE INTO instrument_versions(account_key,symbol,fingerprint,first_observed,payload,market) VALUES (?,?,?,?,?,?)', (key, name, fingerprint, now, payload, market))
                db.execute('INSERT INTO instruments_current VALUES (?,?,?,?,?,?,?) ON CONFLICT(account_key,symbol) DO UPDATE SET fingerprint=excluded.fingerprint,active=1,last_observed=excluded.last_observed,market=excluded.market,enabled=excluded.enabled',
                           (key, name, fingerprint, 1, now, market, int(exclusion(classify(json.loads(payload)), name, self.broker.settings) is None)))
                db.execute('INSERT INTO quote_observations(account_key,symbol,observed_at,tick_time_msc,bid,ask,status,market) VALUES (?,?,?,?,?,?,?,?)',
                    (key, name, now, int(quote.time_msc or quote.time*1000) if quote else None,
                     quote.bid if quote else None, quote.ask if quote else None, status, market))
            names = {o[0] for o in observed}
            changed = [name for name, fingerprint, *_ in observed if previous.get(name) != (fingerprint, True)]
            missing = [name for name, (_, active) in previous.items() if active and name not in names]
            db.execute("UPDATE symbol_discovery SET data_candidate=0,reason='Absent from latest universe',observed_at=? WHERE account_key=?", (now, key))
            for name, market, reason, candidate in decisions:
                db.execute('INSERT INTO symbol_discovery VALUES (?,?,?,?,?,?) ON CONFLICT(account_key,symbol) DO UPDATE SET market=excluded.market,observed_at=excluded.observed_at,reason=excluded.reason,data_candidate=excluded.data_candidate',
                           (key, name, market, now, reason, int(candidate)))
            summary = {'observed_at_utc': now, 'primary_market': 'forex',
                'by_market': {market: {'metadata_candidates': sum(o[5] == market for o in observed),
                    'data_candidates': sum(o[5] == market and o[6] for o in observed)} for market in ('forex', 'crypto')},
                'changed_or_added_symbols': changed, 'removed_or_unclassified_symbols': missing,
                'execution_eligible': False, 'provenance': 'CURRENT_FORWARD_OBSERVATION_NOT_HISTORICAL_FACTS'}
            db.execute('INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', ('market_observation', encoded(summary)))
            if changed or missing:
                db.execute('INSERT INTO events(timestamp,kind,payload) VALUES (?,?,?)', (now, 'instrument_universe_changed', encoded(summary)))
        return summary
