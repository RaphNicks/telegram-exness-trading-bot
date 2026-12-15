"""Offline simulator bundle interface. No broker connection or invented facts."""
import argparse
import csv
from dataclasses import fields
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

from .config import Settings
from .simulator import ExecutionBar, Proposal, PortfolioSimulator, SimulationRejected


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise SimulationRejected('Evaluation dates must be timezone aware')
    return dt.timestamp()


def inside(root, name):
    result = (root / name).resolve()
    if not result.is_relative_to(root.resolve()):
        raise SimulationRejected('Input path escapes bundle directory')
    return result


def csv_output(path, rows, header):
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else header)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, help='JSON metadata with execution CSV, original market CSV references and proposals CSV')
    parser.add_argument('--output', type=Path, default=Path('reports'))
    parser.add_argument('--describe-input', action='store_true', help='Print required field names only, no generated market examples')
    args = parser.parse_args()
    if args.describe_input:
        print(json.dumps({'execution_csv_columns': [f.name for f in fields(ExecutionBar)],
            'proposal_csv_columns': [f.name for f in fields(Proposal)],
            'bundle_fields': ['market', 'evidence_type', 'valuation_model', 'account_currency', 'initial_equity',
                'initial_equity_source', 'execution_csv', 'proposals_csv', 'source_exports',
                'evaluation_start_utc', 'evaluation_end_utc', 'reserved_test_start_utc',
                'strategy_code_file', 'strategy_code_sha256'],
            'source_export_fields': ['market', 'symbol', 'csv', 'sha256', 'point'],
            'allowed_evidence_types': ['ACTUAL_HISTORICAL_FACTS', 'ACTUAL_BARS_WITH_ASSUMED_EXECUTION_FACTS'],
            'warning': 'Field schema only, not historical facts, synthetic fixture or trading approval.'}, indent=2))
        return
    if args.bundle is None:
        parser.error('--bundle is required unless --describe-input is selected')
    root = args.bundle.resolve().parent
    bundle_raw = args.bundle.read_bytes()
    bundle = json.loads(bundle_raw)
    if bundle.get('market') not in ('forex', 'crypto'):
        raise SimulationRejected('Explicit Forex or crypto market provenance is required')
    if bundle['evidence_type'] not in ('ACTUAL_HISTORICAL_FACTS', 'ACTUAL_BARS_WITH_ASSUMED_EXECUTION_FACTS'):
        raise SimulationRejected('Unsupported/unlabelled evidence type')
    if bundle['valuation_model'] != 'LINEAR_CONTRACT' or not bundle['account_currency'].strip() or not bundle['initial_equity_source'].strip():
        raise SimulationRejected('Explicit linear valuation, currency and capital provenance required')
    strategy = inside(root, bundle['strategy_code_file']).read_bytes()
    if hashlib.sha256(strategy).hexdigest() != bundle['strategy_code_sha256']:
        raise SimulationRejected('Strategy code fingerprint mismatch')
    start, end, reserved = [timestamp(bundle[k]) for k in ('evaluation_start_utc', 'evaluation_end_utc', 'reserved_test_start_utc')]
    if not start < end <= reserved:
        raise SimulationRejected('Evaluation overlaps reserved test interval or is invalid')
    source_rows, source_hashes = {}, {}
    for source in bundle['source_exports']:
        if source.get('market') != bundle['market']:
            raise SimulationRejected('Forex and crypto source exports must not be combined')
        symbol = source['symbol']
        if symbol in source_rows:
            raise SimulationRejected('Duplicate source symbol; use one timeframe per portfolio run')
        raw = inside(root, source['csv']).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != source['sha256']:
            raise SimulationRejected('Original market CSV checksum mismatch')
        point = float(source['point'])
        if not math.isfinite(point) or point <= 0:
            raise SimulationRejected('Invalid original symbol point size')
        import io
        original = {}
        for row in csv.DictReader(io.StringIO(raw.decode('utf-8'))):
            t = int(row['time_epoch'])
            if t in original:
                raise SimulationRejected('Duplicate original market timestamp')
            original[t] = {k: float(row[k]) for k in ('open', 'high', 'low', 'close')}
            original[t]['spread'] = int(row['spread_points'])*point
        source_rows[symbol], source_hashes[symbol] = original, digest
    execution_path = inside(root, bundle['execution_csv'])
    execution_raw = execution_path.read_bytes()
    frames = {}
    names = [f.name for f in fields(ExecutionBar)]
    with execution_path.open(encoding='utf-8', newline='') as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != names:
            raise SimulationRejected('Execution CSV must have the documented exact column order')
        for row in reader:
            values = {k: (row[k] if k in ('symbol', 'facts_source') else int(row[k]) if k in ('time', 'seconds') else float(row[k])) for k in names}
            bar = ExecutionBar(**values)
            if not start <= bar.time or bar.time+bar.seconds > end:
                raise SimulationRejected('Execution bars outside evaluation interval')
            original = source_rows.get(bar.symbol, {}).get(bar.time)
            if original is None or any(not math.isclose(getattr(bar, k), original[k], rel_tol=1e-12, abs_tol=0) for k in ('open', 'high', 'low', 'close', 'spread')):
                raise SimulationRejected('Execution OHLC/spread does not match referenced actual market CSV')
            frame = frames.setdefault(bar.time, {})
            if bar.symbol in frame:
                raise SimulationRejected('Duplicate execution symbol/time')
            frame[bar.symbol] = bar
    proposals_path = inside(root, bundle['proposals_csv'])
    proposals_raw = proposals_path.read_bytes()
    proposals = {}
    names = [f.name for f in fields(Proposal)]
    with proposals_path.open(encoding='utf-8', newline='') as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != names:
            raise SimulationRejected('Proposal CSV must have documented exact column order')
        for row in reader:
            data = {k: row[k] if k in ('id', 'symbol', 'side') else float(row[k]) if k in ('stop', 'target') else int(row[k]) for k in names}
            proposal = Proposal(**data)
            proposals.setdefault(proposal.entry_time, []).append(proposal)
    # Research limits use validated defaults, never an implicit live-account configuration.
    risk_settings = Settings()
    result = PortfolioSimulator(float(bundle['initial_equity']), risk_settings).run([frames[t] for t in sorted(frames)], proposals)
    now = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = args.output / ('portfolio-simulation-'+now)
    output.mkdir(parents=True, exist_ok=False)
    trades, curve, rejected = result.pop('trades'), result.pop('equity_curve'), result.pop('rejections')
    csv_output(output / 'trades.csv', trades, ['proposal_id', 'symbol', 'net_account_pnl'])
    csv_output(output / 'equity.csv', curve, ['time', 'cash', 'equity'])
    csv_output(output / 'rejections.csv', rejected, ['proposal_id', 'symbol', 'entry_time', 'reason'])
    # Period starts use prior recorded equity so opening gaps are not silently excluded.
    periods, previous = {}, float(bundle['initial_equity'])
    for point in curve:
        dt = datetime.fromtimestamp(point['bar_open_time'], timezone.utc)
        for kind, date in (('daily', dt.strftime('%Y-%m-%d')), ('monthly', dt.strftime('%Y-%m'))):
            record = periods.setdefault((kind, date), {'period': kind, 'date': date, 'start_equity': previous, 'end_equity': previous})
            record['end_equity'] = point['equity']
        previous = point['equity']
    for record in periods.values():
        record['equity_change'] = record['end_equity']-record['start_equity']
        record['return_fraction'] = record['equity_change']/record['start_equity'] if record['start_equity'] > 0 else None
    csv_output(output / 'periods.csv', list(periods.values()), ['period', 'date', 'start_equity', 'end_equity'])
    pnls = [t['net_account_pnl'] for t in trades]
    wins, losses = [v for v in pnls if v > 0], [v for v in pnls if v < 0]
    result.update({'market': bundle['market'], 'evidence_type': bundle['evidence_type'], 'facts_independently_verified': False,
        'account_currency': bundle['account_currency'], 'initial_equity_source': bundle['initial_equity_source'],
        'risk_limits': {k: getattr(risk_settings, k) for k in ('risk_per_trade', 'daily_loss_limit', 'max_open_risk', 'max_positions', 'max_per_symbol', 'max_spread_fraction')},
        'trade_count': len(trades), 'rejected_proposals': len(rejected),
        'net_expectancy_per_trade': statistics.fmean(pnls) if pnls else None,
        'win_rate': len(wins)/len(pnls) if pnls else None,
        'profit_factor': sum(wins)/-sum(losses) if losses else None,
        'average_win': statistics.fmean(wins) if wins else None,
        'average_loss': statistics.fmean(losses) if losses else None,
        'ambiguous_trades': sum(t['ambiguous'] for t in trades),
        'source_market_csv_hashes': source_hashes, 'bundle_sha256': hashlib.sha256(bundle_raw).hexdigest(),
        'strategy_code_sha256': bundle['strategy_code_sha256'],
        'execution_input_sha256': hashlib.sha256(execution_raw).hexdigest(),
        'proposals_input_sha256': hashlib.sha256(proposals_raw).hexdigest(),
        'engine_sha256': hashlib.sha256(Path(__file__).with_name('simulator.py').read_bytes()).hexdigest(),
        'test_evaluated': False, 'reserved_interval_source': 'Supplied bundle metadata; not independently authenticated.',
        'limitations': ['Single synchronized timeframe per portfolio run; separate runs required for other timeframes.',
            'Only explicitly supported linear-contract P&L; input valuation/cost provenance is not independently authenticated.',
            'Bar spread fixed intrabar; conversion bounds conservative; no true intrabar bid/ask path.',
            'Daily cap latches at sampled opens/closes, not continuously intrabar; day baseline is first observed bar open.',
            'No modeled broker stopout; margin deficits are flagged, not fabricated liquidation prices.',
            'Daily/monthly statistics are simulated equity changes, not demo/live results.',
            'Signal timestamps are checked but external signal-generator look-ahead cannot be proven absent.',
            'No raw-data numerical execution verification was possible in the development environment.',
            'No strategy approval or broker order submission.']})
    (output / 'summary.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    text = ('# Offline portfolio simulation — not trading approval\n\n'
        f"Evidence label: {result['evidence_type']} (not independently authenticated).\n\n"
        f"Trades: {len(trades)}; rejected proposals: {len(rejected)}.\n\n"
        f"Modeled net account-currency P&L: {result['net_account_pnl']:.6f} {result['account_currency']}.\n\n"
        'Read summary.json limitations. Final test interval not evaluated. No strategy approved.\n')
    (output / 'REPORT.md').write_text(text, encoding='utf-8')
    print(text)
    print('Output:', output.resolve())


if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as exc:
        print(f'Simulation refused: {exc}', file=sys.stderr)
        sys.exit(1)
