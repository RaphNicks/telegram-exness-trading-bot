"""Summarize existing real-bar screening trades, without rerunning or tuning strategies."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, help='Existing screening folder; default newest under ./data')
    args = parser.parse_args()
    folder = args.run
    if folder is None:
        runs = sorted(Path('data').glob('exness-demo-*/screening-*/run.json'),
                      key=lambda p: p.parent.name)
        if not runs:
            parser.error('No saved screening run found; use --run')
        folder = runs[-1].parent
    run_bytes = (folder / 'run.json').read_bytes()
    run = json.loads(run_bytes)
    if run.get('evidence') != 'ACTUAL_EXPORTED_BARS_WITH_HYPOTHETICAL_COST_SCENARIO' or run.get('test_evaluated') is not False:
        raise ValueError('Expected a train/validation-only exploratory screening run')
    trade_file = folder / 'trades.csv'
    # No trade export is normal only when all recorded counts are zero.
    expected = sum(r['trades'] for r in run['summaries'])
    raw = trade_file.read_bytes() if trade_file.exists() else b''
    trades = []
    if raw:
        import io
        for row in csv.DictReader(io.StringIO(raw.decode('utf-8'))):
            if row['partition'] not in ('train', 'validation'):
                raise ValueError('Unexpected partition; no held-out test analysis allowed')
            for name in ('scenario_net_r', 'assumed_fees_r', 'r_after_spread_slippage_before_fees'):
                row[name] = float(row[name])
                if not math.isfinite(row[name]):
                    raise ValueError('Non-finite outcome')
            if not math.isclose(row['r_after_spread_slippage_before_fees'] - row['assumed_fees_r'],
                                row['scenario_net_r'], rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError('Trade outcome decomposition mismatch')
            trades.append(row)
    if len(trades) != expected:
        raise ValueError('Trade count differs from run.json')
    for summary in run['summaries']:
        subset = [t for t in trades if all(t[k] == summary[k] for k in ('symbol', 'timeframe', 'candidate', 'partition'))]
        if len(subset) != summary['trades'] or not math.isclose(sum(t['scenario_net_r'] for t in subset), summary['sum_r'], rel_tol=1e-9, abs_tol=1e-8):
            raise ValueError('Trade outcomes differ from saved summary')
    rows = []
    for dimension in ('all', 'timeframe', 'symbol'):
        groups = {}
        # Include zero-trade groups from original summaries; no cherry-picked cells.
        for s in run['summaries']:
            key = (s['partition'], s['candidate'], s[dimension] if dimension != 'all' else 'ALL')
            groups.setdefault(key, [])
        for t in trades:
            groups[(t['partition'], t['candidate'], t[dimension] if dimension != 'all' else 'ALL')].append(t)
        for (partition, candidate, value), subset in sorted(groups.items()):
            n = len(subset)
            avg = lambda key: statistics.fmean(t[key] for t in subset) if n else None
            before = avg('r_after_spread_slippage_before_fees')
            rows.append({'dimension': dimension, 'partition': partition, 'candidate': candidate,
                'group': value, 'trades': n, 'mean_after_spread_slippage_r': before,
                'mean_assumed_commission_carry_r': avg('assumed_fees_r'),
                'mean_scenario_net_r': avg('scenario_net_r'),
                'ambiguous_trades': sum(t['stop_target_same_bar'] == 'True' for t in subset),
                'gap_crossing_trades': sum(t['crossed_missing_interval'] == 'True' for t in subset),
                'small_sample_flag': n < 30})
    def fmt(value):
        return 'N/A' if value is None else f'{value:.4f}'
    lines = ['# Existing-screen diagnostics — no new strategy runs', '',
             'Before fees below still includes modeled spread AND slippage.',
             'Fees means the assumed commission + adverse carry, not verified Exness charges.',
             'No cost-free returns are inferred. All values are price-risk R, not account returns.', '',
             '| Candidate | Validation trades | Before fees R | Assumed fees R | Net R |',
             '|---|---:|---:|---:|---:|']
    for r in rows:
        if r['partition'] == 'validation' and r['dimension'] == 'all':
            lines.append(f'| {r["candidate"]} | {r["trades"]} | {fmt(r["mean_after_spread_slippage_r"])} | {fmt(r["mean_assumed_commission_carry_r"])} | {fmt(r["mean_scenario_net_r"])} |')
    for dimension in ('timeframe', 'symbol'):
        lines += ['', f'## Validation breakdown by {dimension} (all groups, no selection)', '',
                  '| Candidate | Group | Trades | Net R | Ambiguous | Gap crossings |',
                  '|---|---|---:|---:|---:|---:|']
        for r in rows:
            if r['partition'] == 'validation' and r['dimension'] == dimension:
                label = f'{r["trades"]}*' if r['small_sample_flag'] else str(r['trades'])
                lines.append(f'| {r["candidate"]} | {r["group"]} | {label} | {fmt(r["mean_scenario_net_r"])} | {r["ambiguous_trades"]} | {r["gap_crossing_trades"]} |')
    lines += ['', '*Fewer than 30 trades: descriptive only; 30 itself does not establish adequacy.',
              'Positive subgroups are not independent discoveries or approved strategies.',
              'No strategies/parameters changed; reserved test interval was not evaluated.',
              'No winner selected. Trading stays disabled.']
    text = '\n'.join(lines)+'\n'
    (folder / 'DIAGNOSTICS.md').write_text(text, encoding='utf-8')
    payload = {'run_json_sha256': hashlib.sha256(run_bytes).hexdigest(),
               'trades_csv_sha256': hashlib.sha256(raw).hexdigest() if raw else None,
               'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               'rows': rows, 'strategy_approved': False, 'test_evaluated': False}
    (folder / 'diagnostics.json').write_text(json.dumps(payload, indent=2, allow_nan=False), encoding='utf-8')
    with (folder / 'diagnostics.csv').open('w', newline='', encoding='utf-8') as handle:
        if rows:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(text)
    print('Reports saved in:', folder.resolve())


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'Diagnostics stopped: {exc}', file=sys.stderr)
        sys.exit(1)
