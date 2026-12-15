"""Observed broker deals are not completed strategy trades or verified performance."""
import csv
from datetime import datetime, timezone
import json
from pathlib import Path

from .ledger import local_report


def export_ledger(store, root: Path):
    key = store.get('ledger_account_key')
    if not key:
        raise RuntimeError('No account has been observed')
    folder = root / ('ledger-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    folder.mkdir(parents=True, exist_ok=False)
    (folder / 'observation.json').write_text(json.dumps(local_report(store), indent=2, allow_nan=False), encoding='utf-8')
    tables = ('broker_positions', 'broker_orders', 'broker_deals', 'broker_order_history', 'instrument_versions', 'instruments_current', 'quote_observations')
    for table in tables:
        order = 'ticket' if table.startswith('broker_') else 'symbol'
        cursor = store.db.execute(f'SELECT * FROM {table} WHERE account_key=? ORDER BY {order}', (key,))
        names = [d[0] for d in cursor.description]
        with (folder / (table+'.csv')).open('w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle)
            writer.writerow(names)
            writer.writerows(cursor)
    (folder / 'README.md').write_text(
        '# Private broker ledger export\n\nActual recorded observations, not simulated trades or strategy returns.\n'
        'May contain account identifiers, ticket numbers and broker comments. Do not publish.\n'
        'Missing history is not proof of no prior activity. Magic/comment ownership remains unverified.\n'
        'Positions marked absent are not an instruction to close or evidence of completed trade matching.\n', encoding='utf-8')
    return folder


def account_deal_cashflow(store):
    """Return observed monetary deal components, explicitly not return statistics."""
    key = store.get('ledger_account_key')
    if not key:
        return None
    totals = {k: 0.0 for k in ('profit', 'commission', 'swap', 'fee')}
    count = 0
    for row in store.db.execute('SELECT payload FROM broker_deals WHERE account_key=?', (key,)):
        deal = json.loads(row[0])
        count += 1
        for k in totals:
            totals[k] += float(deal.get(k, 0))
    return {'deals': count, 'components': totals, 'sum_components': sum(totals.values()),
            'scope': 'All observed account deals, including external/cash adjustments; not strategy P&L or returns.',
            'coverage': 'Initial rolling 30-day history plus later observations; not guaranteed lifetime complete.'}
