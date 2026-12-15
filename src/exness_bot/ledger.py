"""Transactional read-only broker ledger. Observing state never authorizes a trade."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math

from .broker import BrokerError

UTC = timezone.utc


def encoded(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(',', ':'))


def account_key(login, server):
    return hashlib.sha256(encoded([int(login), server]).encode()).hexdigest()


def records(values):
    return [v._asdict() for v in values]


def signature(values, fields):
    return sorted(encoded({k: v.get(k) for k in fields}) for v in values)


@dataclass(frozen=True)
class Observation:
    started: datetime
    finished: datetime
    history_start: datetime
    history_end: datetime
    account: dict
    positions: list
    orders: list
    deals: list
    history_orders: list
    stop_risk: dict
    valuation_failures: list
    stable: bool
    hedging: bool
    exit_deal_entries: tuple


class Reconciler:
    def __init__(self, broker, store, settings):
        self.broker, self.store, self.settings = broker, store, settings

    def capture(self):
        started = datetime.now(UTC)
        a = self.broker.account()
        key = account_key(a.login, a.server)
        bound = self.store.get('ledger_account_key')
        if bound is not None and bound != key:
            raise BrokerError('State directory is bound to a different account; use a separate state directory')
        prior_currency = self.store.db.execute('SELECT currency FROM accounts WHERE account_key=?', (key,)).fetchone()
        if prior_currency is not None and prior_currency[0] != a.currency:
            raise BrokerError('Account currency changed; refusing to mix ledger denominations')
        checkpoint = self.store.db.execute('SELECT history_through FROM ledger_checkpoints WHERE account_key=?', (key,)).fetchone()
        # Overlap handles repeated responses and recent corrections; unique tickets deduplicate.
        history_start = datetime.fromisoformat(checkpoint[0]) - timedelta(days=1) if checkpoint else started - timedelta(days=30)
        if history_start > started:
            raise BrokerError('History checkpoint is in the future; verify computer time')
        p1, o1 = self.broker.all_positions(), self.broker.pending_orders()
        history_end = datetime.now(UTC)
        deals = self.broker.deal_history(history_start, history_end)
        history_orders = self.broker.order_history(history_start, history_end)
        risks, failures = {}, []
        for p in p1:
            try:
                risks[str(p.ticket)] = self.broker.position_risk(p)
            except BrokerError:
                failures.append(int(p.ticket))
        p2, o2 = self.broker.all_positions(), self.broker.pending_orders()
        final = self.broker.account()
        if (a.login, a.server) != (final.login, final.server):
            raise BrokerError('Account identity changed while collecting broker state')
        positions, orders = records(p2), records(o2)
        # Exclude continuously changing marks/profit, but include execution-sensitive fields.
        stable = (signature(records(p1), ('ticket', 'identifier', 'symbol', 'type', 'volume', 'price_open', 'sl', 'tp', 'magic', 'comment', 'time_update_msc')) ==
                  signature(positions, ('ticket', 'identifier', 'symbol', 'type', 'volume', 'price_open', 'sl', 'tp', 'magic', 'comment', 'time_update_msc')) and
                  signature(records(o1), ('ticket', 'symbol', 'type', 'state', 'volume_initial', 'volume_current', 'price_open', 'sl', 'tp', 'magic', 'comment', 'time_expiration', 'type_filling')) ==
                  signature(orders, ('ticket', 'symbol', 'type', 'state', 'volume_initial', 'volume_current', 'price_open', 'sl', 'tp', 'magic', 'comment', 'time_expiration', 'type_filling')))
        if not stable:
            raise BrokerError("Broker positions/orders changed during capture; retry a later read-only observation")
        account = {name: getattr(final, name) for name in ('login', 'server', 'currency', 'company',
            'margin_mode', 'balance', 'equity', 'margin', 'margin_free', 'profit', 'trade_allowed', 'trade_expert')}
        if any(not math.isfinite(float(account[k])) for k in ('balance', 'equity', 'margin', 'margin_free', 'profit')):
            raise BrokerError('Non-finite account values')
        if account['equity'] <= 0:
            raise BrokerError('Account equity is nonpositive')
        finished = datetime.now(UTC)
        if finished < history_end or history_end < started:
            raise BrokerError('Computer time moved backwards during broker observation')
        api = self.broker.api
        return Observation(started, finished, history_start, history_end, account,
            positions, orders, records(deals), records(history_orders), risks, failures, stable,
            final.margin_mode == api.ACCOUNT_MARGIN_MODE_RETAIL_HEDGING,
            (api.DEAL_ENTRY_OUT, api.DEAL_ENTRY_OUT_BY, api.DEAL_ENTRY_INOUT))

    def run(self):
        try:
            return self.persist(self.capture())
        except Exception as exc:
            self.store.set('paused', True)
            self.store.set('reconciliation_session_valid', False)
            self.store.set('reconciliation', {'observation_complete': False, 'entries_authorized': False,
                'last_attempt_utc': datetime.now(UTC).isoformat(), 'failure_class': type(exc).__name__})
            self.store.event('reconciliation_failed', {'failure_class': type(exc).__name__})
            raise

    def persist(self, observation):
        o = observation
        a = o.account
        key = account_key(a['login'], a['server'])
        now = o.finished.isoformat()
        issues = []
        if not o.stable:
            issues.append(('BROKER_CHANGED_DURING_CAPTURE', 'Two position/order reads differ; observation is not atomic.'))
        if not o.hedging:
            issues.append(('NETTING_OWNERSHIP_UNSUPPORTED', 'Merged position ownership cannot be inferred from magic/comment.'))
        if not a['trade_allowed'] or not a['trade_expert']:
            issues.append(('ACCOUNT_EXECUTION_PERMISSION_DISABLED', 'Read-only observation allowed; execution not permitted.'))
        if o.valuation_failures:
            issues.append(('STOP_RISK_UNKNOWN', {'tickets': o.valuation_failures}))
        if o.orders:
            issues.append(('PENDING_ORDER_EXPOSURE_REQUIRES_REVIEW', {'count': len(o.orders)}))
        def ownership(record):
            magic = record.get('magic') == self.settings.magic
            comment = str(record.get('comment') or '').startswith('TEB:')
            if magic and comment:
                return 'tagged_unverified'
            return 'ownership_conflict' if magic or comment else 'external'
        if any(ownership(p) != 'external' for p in o.positions + o.orders):
            issues.append(('TAGGED_OWNERSHIP_NOT_PROVEN', 'Magic/comment are hints, not proof of an application execution intent.'))
        if any(ownership(p) == 'external' for p in o.positions):
            issues.append(('EXTERNAL_EXPOSURE_PRESENT', 'External positions are observed but never managed.'))
        # Validate JSON before opening a write transaction; NaN never enters records.
        for collection in (o.positions, o.orders, o.deals, o.history_orders):
            encoded(collection)
        daily_day = o.finished.date().isoformat()
        with self.store.db as db:
            bound = self.store.get('ledger_account_key')
            if bound is not None and bound != key:
                raise BrokerError('Account binding conflict')
            db.execute('INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(account_key) DO UPDATE SET currency=excluded.currency,company=excluded.company,margin_mode=excluded.margin_mode,last_seen=excluded.last_seen',
                       (key, a['login'], a['server'], a['currency'], a['company'], a['margin_mode'], now, now))
            legacy = db.execute("SELECT COUNT(*) FROM intents WHERE status NOT IN ('cancelled','resolved')").fetchone()[0]
            unresolved = db.execute("SELECT COUNT(*) FROM execution_intents WHERE account_key=? AND status NOT IN ('cancelled','resolved')", (key,)).fetchone()[0]
            if legacy or unresolved:
                issues.append(('UNRESOLVED_EXECUTION_INTENTS', {'legacy': legacy, 'account_scoped': unresolved}))
            # A first observation is NOT midnight equity. Keep origin explicit, never reset on restart.
            db.execute('INSERT OR IGNORE INTO daily_equity_observations VALUES (?,?,?,?,?,0)',
                       (key, daily_day, now, a['equity'], 'first_observed_not_verified_midnight'))
            baseline, loss_latched = db.execute('SELECT equity,loss_latched FROM daily_equity_observations WHERE account_key=? AND utc_day=?', (key, daily_day)).fetchone()
            if a['equity'] <= baseline * (1-self.settings.daily_loss_limit):
                loss_latched = 1
                db.execute('UPDATE daily_equity_observations SET loss_latched=1 WHERE account_key=? AND utc_day=?', (key, daily_day))
            if loss_latched:
                issues.append(('OBSERVED_DAILY_LOSS_LATCHED', 'Equity breached loss cap relative to first observed daily equity.'))
            issues.append(('MIDNIGHT_EQUITY_NOT_VERIFIED', 'Daily observation is not an authenticated start-of-day equity baseline.'))
            # Always blocked independently of the success of read-only reconciliation.
            issues.append(('FOREX_PORTFOLIO_LIMITS_PENDING_REVIEW', 'Legacy caps retained visibly; currency/consecutive-loss/drawdown limits need owner review.'))
            issues.append(('STRATEGY_AND_EXECUTION_NOT_APPROVED', 'No validated strategy or enabled order-submission path.'))
            previous_positions = {r[0]: r for r in db.execute('SELECT ticket,identifier,payload,last_seen_run FROM broker_positions WHERE account_key=? AND status="open"', (key,))}
            previous_orders = {r[0] for r in db.execute('SELECT ticket FROM broker_orders WHERE account_key=? AND status="pending"', (key,))}
            run_id = db.execute('INSERT INTO reconciliation_runs(account_key,started_at,finished_at,status,history_start,history_end,summary) VALUES (?,?,?,?,?,?,?)',
                (key, o.started.isoformat(), now, 'observed' if o.stable else 'unstable', o.history_start.isoformat(), o.history_end.isoformat(), '{}')).lastrowid
            db.execute('INSERT INTO account_snapshots VALUES (?,?,?,?,?,?)',
                       (run_id, a['balance'], a['equity'], a['margin'], a['margin_free'], a['profit']))
            for deal in o.deals:
                db.execute('INSERT INTO broker_deals VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(account_key,ticket) DO UPDATE SET payload=excluded.payload,ownership=excluded.ownership',
                    (key, deal['ticket'], deal.get('position_id', 0), deal.get('order', 0), deal.get('symbol', ''), deal.get('time_msc', int(deal.get('time', 0))*1000), ownership(deal), encoded(deal)))
            for order in o.history_orders:
                db.execute('INSERT INTO broker_order_history VALUES (?,?,?) ON CONFLICT(account_key,ticket) DO UPDATE SET payload=excluded.payload', (key, order['ticket'], encoded(order)))
            for p in o.positions:
                db.execute('INSERT INTO broker_positions VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(account_key,ticket) DO UPDATE SET identifier=excluded.identifier,symbol=excluded.symbol,ownership=excluded.ownership,status=excluded.status,last_seen_run=excluded.last_seen_run,payload=excluded.payload',
                    (key, p['ticket'], p['identifier'], p['symbol'], ownership(p), 'open', run_id, encoded(p)))
            for order in o.orders:
                db.execute('INSERT INTO broker_orders VALUES (?,?,?,?,?,?,?) ON CONFLICT(account_key,ticket) DO UPDATE SET symbol=excluded.symbol,ownership=excluded.ownership,status=excluded.status,last_seen_run=excluded.last_seen_run,payload=excluded.payload',
                    (key, order['ticket'], order['symbol'], ownership(order), 'pending', run_id, encoded(order)))
            disappeared_positions = set(previous_positions)-{p['ticket'] for p in o.positions}
            disappeared_orders = previous_orders-{p['ticket'] for p in o.orders}
            if o.stable:
                for ticket in disappeared_positions:
                    identifier = previous_positions[ticket][1]
                    prior_run = db.execute('SELECT started_at FROM reconciliation_runs WHERE id=?', (previous_positions[ticket][3],)).fetchone()[0]
                    since = int(datetime.fromisoformat(prior_run).timestamp()*1000)
                    evidence = [d for d in o.deals if d.get('position_id') == identifier and d.get('entry') in o.exit_deal_entries and d.get('time_msc', 0) >= since]
                    status = 'absent_with_exit_evidence' if evidence else 'absent_unresolved'
                    db.execute('UPDATE broker_positions SET status=? WHERE account_key=? AND ticket=?', (status, key, ticket))
                    issues.append(('POSITION_DISAPPEARED_REQUIRES_REVIEW', {'ticket': ticket, 'status': status}))
                history_tickets = {r['ticket'] for r in o.history_orders}
                for ticket in disappeared_orders:
                    status = 'absent_with_history' if ticket in history_tickets else 'absent_unresolved'
                    db.execute('UPDATE broker_orders SET status=? WHERE account_key=? AND ticket=?', (status, key, ticket))
                    if status == 'absent_unresolved':
                        issues.append(('ORDER_DISAPPEARED_WITHOUT_HISTORY', {'ticket': ticket}))
            # Unresolved absences remain blockers across later successful captures.
            unresolved_positions = db.execute('SELECT COUNT(*) FROM broker_positions WHERE account_key=? AND status LIKE "absent%"', (key,)).fetchone()[0]
            unresolved_orders = db.execute('SELECT COUNT(*) FROM broker_orders WHERE account_key=? AND status="absent_unresolved"', (key,)).fetchone()[0]
            if unresolved_positions or unresolved_orders:
                issues.append(('PERSISTENT_ABSENCE_REVIEW_REQUIRED', {'positions': unresolved_positions, 'orders': unresolved_orders}))
            price_risk = sum(o.stop_risk.values()) if not o.valuation_failures and o.stable else None
            if price_risk is not None and price_risk >= a['equity']*self.settings.max_open_risk:
                issues.append(('OBSERVED_OPEN_PRICE_RISK_LIMIT', 'Observed price risk reaches aggregate limit; future fees unverified.'))
            summary = {'observation_complete': o.stable, 'entries_authorized': False,
                'observed_at_utc': now, 'run_id': run_id, 'currency': a['currency'],
                'positions_all': len(o.positions), 'pending_orders_all': len(o.orders),
                'tagged_positions_unverified': sum(ownership(p) == 'tagged_unverified' for p in o.positions),
                'history_deals_returned': len(o.deals), 'history_orders_returned': len(o.history_orders),
                'history_start_utc': o.history_start.isoformat(), 'history_end_utc': o.history_end.isoformat(),
                'history_is_account_lifetime_complete': False,
                'observed_remaining_stop_price_risk': price_risk,
                'risk_excludes_unverified_future_costs': True,
                'daily_observed_baseline': baseline, 'daily_loss_latched': bool(loss_latched),
                'blockers': [code for code, _ in issues],
                'changes': {'positions_modified': sum(
                    signature([p], ('symbol','type','volume','price_open','sl','tp','magic','comment')) !=
                    signature([json.loads(previous_positions[p['ticket']][2])], ('symbol','type','volume','price_open','sl','tp','magic','comment'))
                    for p in o.positions if p['ticket'] in previous_positions),
                            'positions_newly_seen': len(set(p['ticket'] for p in o.positions)-set(previous_positions)),
                            'positions_absent': len(disappeared_positions) if o.stable else 0,
                            'pending_orders_absent': len(disappeared_orders) if o.stable else 0}}
            db.execute('UPDATE reconciliation_runs SET summary=? WHERE id=?', (encoded(summary), run_id))
            for code, details in issues:
                db.execute('INSERT INTO reconciliation_issues(run_id,code,details) VALUES (?,?,?)', (run_id, code, encoded(details)))
            if o.stable:
                db.execute('INSERT INTO ledger_checkpoints VALUES (?,?) ON CONFLICT(account_key) DO UPDATE SET history_through=excluded.history_through', (key, o.history_end.isoformat()))
            for state_key, value in (('ledger_account_key', key), ('reconciliation', summary), ('reconciliation_session_valid', True), ('paused', True)):
                db.execute('INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (state_key, encoded(value)))
            db.execute('INSERT INTO events(timestamp,kind,payload) VALUES (?,?,?)', (now, 'broker_observation', encoded(summary)))
        return summary


def local_report(store):
    """Private local report. Last observation is not guaranteed fresh."""
    state = store.get('reconciliation', {'observation_complete': False, 'entries_authorized': False})
    key = store.get('ledger_account_key')
    counts = {}
    if key:
        for table in ('broker_positions', 'broker_orders', 'broker_deals', 'broker_order_history'):
            counts[table] = store.db.execute(f'SELECT COUNT(*) FROM {table} WHERE account_key=?', (key,)).fetchone()[0]
    return {'last_observation': state, 'stored_record_counts': counts,
            'warning': 'Historical local observation only; not a fresh broker read or execution approval.'}


def recent_deals(store, limit=10):
    key = store.get('ledger_account_key')
    if not key:
        return []
    return [json.loads(row[0]) for row in store.db.execute(
        'SELECT payload FROM broker_deals WHERE account_key=? ORDER BY time_msc DESC,ticket DESC LIMIT ?',
        (key, min(max(int(limit), 1), 50)))]
