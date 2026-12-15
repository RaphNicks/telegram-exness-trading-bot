"""Exploratory, price-risk-normalized screening on real exported bars; NOT trading approval."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

SECONDS = {'M5': 300, 'M15': 900, 'M30': 1800, 'H1': 3600, 'H4': 14400}
NAMES = ('trend_pullback', 'volatility_breakout', 'range_fade',
         'momentum_acceleration', 'mean_reversion', 'market_structure')
MAX_HOLD = 24


def stamp(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def load(folder, dataset, point):
    path = (folder / dataset['file']).resolve()
    if not path.is_relative_to(folder.resolve()):
        raise ValueError('CSV path escapes collection folder')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != dataset['sha256']:
        raise ValueError(f'Checksum mismatch: {dataset["symbol"]} {dataset["timeframe"]}')
    rows = []
    seconds = SECONDS[dataset['timeframe']]
    with path.open(encoding='utf-8', newline='') as handle:
        for r in csv.DictReader(handle):
            row = {k: float(r[k]) for k in ('open', 'high', 'low', 'close')}
            row['time'] = int(r['time_epoch'])
            row['spread'] = int(r['spread_points']) * point
            if not all(math.isfinite(row[k]) and row[k] > 0 for k in ('open', 'high', 'low', 'close')):
                raise ValueError('Non-finite/nonpositive OHLC')
            if not row['low'] <= min(row['open'], row['close']) <= max(row['open'], row['close']) <= row['high']:
                raise ValueError('Invalid OHLC')
            if row['spread'] < 0 or row['time'] % seconds:
                raise ValueError('Invalid spread or time grid')
            if rows and row['time'] <= rows[-1]['time']:
                raise ValueError('Unordered/duplicate timestamps')
            rows.append(row)
    if len(rows) != dataset['rows'] or not rows:
        raise ValueError('Empty data or row count mismatch')
    return rows


def features(rows, seconds):
    """Only completed bars <= s are read when constructing proposals at s."""
    closes = [r['close'] for r in rows]
    tr = [r['high'] - r['low'] if i == 0 else max(r['high'] - r['low'],
          abs(r['high'] - closes[i-1]), abs(r['low'] - closes[i-1])) for i, r in enumerate(rows)]
    result = [None] * len(rows)
    pivot_high = pivot_low = None
    segment_start = 0
    for s, r in enumerate(rows):
        if s and r['time'] - rows[s-1]['time'] != seconds:
            segment_start, pivot_high, pivot_low = s, None, None
        # A pivot at s-2 is only confirmed after the close at s.
        if s - segment_start >= 4:
            p = s - 2
            if all(rows[p]['high'] > rows[j]['high'] for j in range(p-2, p+3) if j != p):
                pivot_high = rows[p]['high']
            if all(rows[p]['low'] < rows[j]['low'] for j in range(p-2, p+3) if j != p):
                pivot_low = rows[p]['low']
        if s - segment_start < 54:
            continue
        avg = lambda n, end=s: statistics.fmean(closes[end-n+1:end+1])
        atr = statistics.fmean(tr[s-13:s+1])
        if atr <= 0:
            continue
        c, previous = closes[s], closes[s-1]
        proposals = {}
        # Proposal: (side, stop distance or absolute stop, target distance or
        # absolute target, holding bars, absolute stop?, absolute target?).
        if c > avg(50) > avg(50, s-5) and previous < avg(10, s-1) and c > avg(10):
            proposals['trend_pullback'] = (1, 2*atr, 3*atr, 24, False, False)
        elif c < avg(50) < avg(50, s-5) and previous > avg(10, s-1) and c < avg(10):
            proposals['trend_pullback'] = (-1, 2*atr, 3*atr, 24, False, False)
        if tr[s] > 1.5 * statistics.median(tr[s-20:s]):
            if c > max(x['high'] for x in rows[s-20:s]):
                proposals['volatility_breakout'] = (1, 1.5*atr, 3*atr, 16, False, False)
            elif c < min(x['low'] for x in rows[s-20:s]):
                proposals['volatility_breakout'] = (-1, 1.5*atr, 3*atr, 16, False, False)
        hi, lo = max(x['high'] for x in rows[s-40:s]), min(x['low'] for x in rows[s-40:s])
        width = hi - lo
        if 0 < width < 4*atr:
            if lo <= c <= lo + .1*width and c > previous:
                proposals['range_fade'] = (1, atr, (hi+lo)/2, 12, False, True)
            elif hi - .1*width <= c <= hi and c < previous:
                proposals['range_fade'] = (-1, atr, (hi+lo)/2, 12, False, True)
        r6, r12 = c / closes[s-6] - 1, c / closes[s-12] - 1
        if r6*r12 > 0 and abs(r6) > abs(r12) > atr/c:
            proposals['momentum_acceleration'] = (1 if r6 > 0 else -1, 1.5*atr, 2.5*atr, 12, False, False)
        sd = statistics.pstdev(closes[s-20:s])
        if sd > 0 and abs(c - avg(20)) > 2.5*sd:
            proposals['mean_reversion'] = (-1 if c > avg(20) else 1, 2*atr, avg(20), 8, False, True)
        if pivot_high is not None and pivot_low is not None:
            if previous <= pivot_high < c and 0 < c-pivot_low <= 4*atr:
                proposals['market_structure'] = (1, pivot_low, 2, 24, True, False)
            elif previous >= pivot_low > c and 0 < pivot_high-c <= 4*atr:
                proposals['market_structure'] = (-1, pivot_high, 2, 24, True, False)
        result[s] = (atr, proposals)
    return result


def simulate(rows, signals, name, seconds, left, right, costs):
    trades = []
    # No entry with insufficient room for maximum hold + a full extra bar.
    # This purge avoids truncated outcomes at partition boundaries.
    i = 55
    while i < len(rows):
        bar, prior = rows[i], rows[i-1]
        if bar['time'] < left or bar['time'] + (MAX_HOLD+1)*seconds > right:
            i += 1
            continue
        if prior['time'] < left or bar['time'] - prior['time'] != seconds or signals[i-1] is None:
            i += 1
            continue
        atr, proposals = signals[i-1]
        proposal = proposals.get(name)
        if proposal is None:
            i += 1
            continue
        side, stop_arg, target_arg, holding, absolute_stop, absolute_target = proposal
        slip, commission, carry = costs
        quoted_entry = bar['open'] + (bar['spread'] if side == 1 else 0)
        entry = quoted_entry * (1 + side*slip)
        stop = stop_arg if absolute_stop else entry - side*stop_arg
        risk = side*(entry-stop)
        target = target_arg if absolute_target else entry + side*(2*risk if absolute_stop else target_arg)
        if (risk <= 0 or stop <= 0 or target <= 0 or side*(target-entry) <= 0 or
                (absolute_stop and risk > 4*atr) or bar['spread'] / bar['open'] > .002 or
                (name == 'momentum_acceleration' and abs(bar['open']-prior['close']) > risk)):
            i += 1
            continue
        exit_price = exit_index = reason = None
        ambiguous = False
        gap_seen = False
        for j in range(i, min(i+holding, len(rows))):
            b = rows[j]
            if b['time'] + seconds > right:
                break
            gap_seen |= j > i and b['time'] - rows[j-1]['time'] != seconds
            # Bid-chart assumption: long exits on bid, short exits on modeled ask.
            spread = b['spread'] if side == -1 else 0
            op, hi, lo = b['open']+spread, b['high']+spread, b['low']+spread
            stop_gap = op <= stop if side == 1 else op >= stop
            target_gap = op >= target if side == 1 else op <= target
            hit_stop = lo <= stop if side == 1 else hi >= stop
            hit_target = hi >= target if side == 1 else lo <= target
            if stop_gap:
                exit_price, reason = op, 'stop_at_open'
            elif target_gap:
                exit_price, reason = target, 'target_at_open_no_improvement'
            elif hit_stop:
                exit_price, reason = stop, 'stop'
                ambiguous = hit_target
            elif hit_target:
                exit_price, reason = target, 'target'
            elif j == i+holding-1:
                exit_price, reason = b['close']+spread, 'time_exit'
            if exit_price is not None:
                exit_index = j
                break
        if exit_index is None:
            # Never score a trade whose complete exit cannot be observed.
            i += holding
            continue
        exit_price *= 1 - side*slip
        # Charge through exit bar end: conservative upper bound for intrabar holding.
        duration_days = (rows[exit_index]['time'] + seconds - bar['time']) / 86400
        fees = commission * (entry + exit_price) + carry * entry * duration_days
        gross_r = side*(exit_price-entry)/risk
        trades.append({'signal_time_utc': stamp(prior['time']+seconds),
                       'entry_time_utc': stamp(bar['time']),
                       'exit_bar_open_utc': stamp(rows[exit_index]['time']),
                       'exit_time_precision': 'BAR_ONLY', 'side': 'buy' if side == 1 else 'sell',
                       'entry': entry, 'exit': exit_price, 'stop': stop, 'target': target,
                       'price_risk': risk, 'r_after_spread_slippage_before_fees': gross_r,
                       'assumed_fees_r': fees/risk, 'scenario_net_r': gross_r-fees/risk,
                       'exit_reason': reason, 'stop_target_same_bar': ambiguous,
                       'crossed_missing_interval': gap_seen})
        # No stacking and no entry based on a signal formed while holding a position.
        i = exit_index + 2
    return trades


def metrics(trades):
    values = [t['scenario_net_r'] for t in trades]
    wins, losses = [v for v in values if v > 0], [v for v in values if v < 0]
    equity = peak = drawdown = 0
    for v in values:
        equity += v
        peak = max(peak, equity)
        drawdown = max(drawdown, peak-equity)
    return {'trades': len(values), 'mean_r': statistics.fmean(values) if values else None,
            'sum_r': sum(values), 'profit_factor': sum(wins)/-sum(losses) if losses else None,
            'win_rate': len(wins)/len(values) if values else None,
            'mean_win_r': statistics.fmean(wins) if wins else None,
            'mean_loss_r': statistics.fmean(losses) if losses else None,
            'closed_trade_drawdown_r': drawdown,
            'ambiguous_trades': sum(t['stop_target_same_bar'] for t in trades),
            'gap_crossing_trades': sum(t['crossed_missing_interval'] for t in trades)}


def write_csv(path, rows):
    if not rows:
        return
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path)
    parser.add_argument('--commission-bps-per-side', type=float, required=True)
    parser.add_argument('--slippage-bps-per-side', type=float, required=True)
    parser.add_argument('--carry-bps-per-day', type=float, required=True,
                        help='Adverse modeled carrying cost, NOT verified broker swaps')
    args = parser.parse_args()
    bps = (args.slippage_bps_per_side, args.commission_bps_per_side, args.carry_bps_per_day)
    if any(not math.isfinite(v) or v < 0 or v > 100 for v in bps):
        parser.error('Cost assumptions must be finite, nonnegative and <=100 bps')
    folder = args.folder
    if folder is None:
        completed = sorted(p for p in Path('data').glob('exness-demo-*') if (p / 'AUDIT.md').is_file())
        if not completed:
            parser.error('No audited export under ./data; specify --folder')
        folder = completed[-1]
    manifest_raw = (folder / 'manifest.json').read_bytes()
    manifest = json.loads(manifest_raw)
    if manifest.get('market', 'legacy_crypto') not in ('crypto', 'legacy_crypto'):
        raise ValueError('Legacy crypto screen cannot be used as Forex strategy research')
    if manifest.get('evidence') != 'ACTUAL_MT5_DEMO_EXPORT_NOT_A_BACKTEST':
        raise ValueError('Expected actual demo collector manifest')
    audit = json.loads((folder / 'audit.json').read_text(encoding='utf-8'))
    if audit['source_manifest_sha256'] != hashlib.sha256(manifest_raw).hexdigest():
        raise ValueError('Audit is stale; rerun analyzer')
    if audit.get('identical_time_ohlc_histories'):
        raise ValueError('Resolve identical histories before screening')
    if any(not r['checksum_ok'] or r['invalid_rows'] or r['unordered_or_duplicate'] or r['off_grid_rows'] for r in audit['datasets']):
        raise ValueError('Resolve audit integrity failures before screening')
    specs = {r['symbol']: r['specifications'] for r in manifest['instruments']}
    loaded, skipped = [], []
    requested_start = datetime.fromisoformat(manifest['requested_start_utc']).timestamp()
    requested_end = datetime.fromisoformat(manifest['requested_end_utc']).timestamp()
    for d in manifest['datasets']:
        spec = specs[d['symbol']]
        if (spec.get('chart_mode') != 0 or d.get('request_errors') or
                d.get('conflicting_duplicates_first_kept', 0) or d.get('invalid_ohlc_excluded', 0)):
            skipped.append({'symbol': d['symbol'], 'timeframe': d['timeframe'], 'reason': 'Unsupported non-bid chart or source integrity concern'})
            continue
        point = float(spec.get('point', 0))
        if not math.isfinite(point) or point <= 0:
            raise ValueError('Missing/invalid point size')
        rows = load(folder, d, point)
        seconds = SECONDS[d['timeframe']]
        if rows[0]['time'] < requested_start or rows[-1]['time']+seconds > requested_end:
            raise ValueError('Rows outside requested completed-bar bounds')
        if len(rows) < 1000:
            skipped.append({'symbol': d['symbol'], 'timeframe': d['timeframe'], 'reason': 'Fewer than 1000 bars; exploratory screening minimum'})
            continue
        loaded.append((d, rows))
    if not loaded:
        raise ValueError('No supported datasets with >=1000 rows')
    # Same calendar boundaries across all included instruments/timeframes.
    left = max(rows[0]['time'] for _, rows in loaded)
    right = min(rows[-1]['time']+SECONDS[d['timeframe']] for d, rows in loaded)
    span = right-left
    if span <= 0:
        raise ValueError('No common data interval')
    train_end, validation_end = left+.6*span, left+.8*span
    partitions = [('train', left, train_end), ('validation', train_end, validation_end)]
    output = folder / ('screening-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    output.mkdir(exist_ok=False)
    all_trades, summaries = [], []
    for d, rows in loaded:
        print(f'Screening {d["symbol"]} {d["timeframe"]} ...', flush=True)
        seconds = SECONDS[d['timeframe']]
        signals = features(rows, seconds)
        for name in NAMES:
            for partition, begin, finish in partitions:
                trades = simulate(rows, signals, name, seconds, begin, finish, tuple(v/10000 for v in bps))
                for trade in trades:
                    all_trades.append({'symbol': d['symbol'], 'timeframe': d['timeframe'],
                                       'candidate': name, 'partition': partition, **trade})
                summaries.append({'symbol': d['symbol'], 'timeframe': d['timeframe'],
                                  'candidate': name, 'partition': partition, **metrics(trades)})
    # Daily/monthly outputs attribute realized R to the exit bar, not equity returns.
    periods = {}
    for t in all_trades:
        for period, date in [('daily', t['exit_bar_open_utc'][:10]), ('monthly', t['exit_bar_open_utc'][:7])]:
            key = (period, date, t['symbol'], t['timeframe'], t['candidate'], t['partition'])
            periods.setdefault(key, []).append(t)
    periodic = [{'period': key[0], 'date': key[1], 'symbol': key[2], 'timeframe': key[3],
                 'candidate': key[4], 'partition': key[5], 'trades': len(ts),
                 'scenario_realized_r': sum(t['scenario_net_r'] for t in ts)} for key, ts in sorted(periods.items())]
    write_csv(output / 'trades.csv', all_trades)
    write_csv(output / 'summary.csv', summaries)
    write_csv(output / 'periodic.csv', periodic)
    metadata = {'evidence': 'ACTUAL_EXPORTED_BARS_WITH_HYPOTHETICAL_COST_SCENARIO',
        'market': 'crypto', 'strategy_family': 'legacy_crypto_exploration',
        'source_manifest_sha256': hashlib.sha256(manifest_raw).hexdigest(),
        'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'costs_bps': {'slippage_per_side': bps[0], 'commission_per_side': bps[1], 'adverse_carry_per_day': bps[2]},
        'train_utc': [stamp(left), stamp(train_end)], 'validation_utc': [stamp(train_end), stamp(validation_end)],
        'reserved_test_utc': [stamp(validation_end), stamp(right)], 'test_evaluated': False,
        'candidate_names': NAMES, 'skipped': skipped, 'summaries': summaries, 'strategy_approved': False,
        'limitations': ['Exploratory signal screen only, not broker-specification-complete account simulation.',
            'No lots, margin, account-currency valuation, tick-grid/stops-level enforcement or portfolio risk sizing.',
            'Bar spread is applied unchanged across each bar; actual ask OHLC is unavailable.',
            'Bid-chart metadata is current, not a historical chart-mode guarantee.',
            'Costs are user-supplied scenarios, not verified broker commission/swaps/slippage.',
            'Fixed exits, stop-first ambiguity and adverse next-open stop gaps; spread can vary within bars.',
            'Exit timestamps are bar-open labels, not known intrabar fill times.',
            'Closed-trade drawdown in R excludes intratrade floating losses.',
            'Small sample, correlated instruments and multiple trials: no robustness or profitability conclusion.',
            'All six candidates use one fixed parameter set; no optimization or candidate selection.',
            'Final 20% calendar interval is reserved; no test trades are scored.',
            'No forward execution, live account access or trading approval.']}
    (output / 'run.json').write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding='utf-8')
    lines = ['# Exploratory strategy screen — NOT trading approval', '',
             'Actual exported bars; hypothetical costs; no account-currency profit claims.',
             f'Costs (bps): slippage/side={bps[0]}, commission/side={bps[1]}, adverse carry/day={bps[2]}',
             f'Train: {stamp(left)} to {stamp(train_end)}',
             f'Validation: {stamp(train_end)} to {stamp(validation_end)}',
             'Final 20% reserved and NOT evaluated.', '',
             '| Candidate | Train trades | Validation trades | Validation mean R* |',
             '|---|---:|---:|---:|']
    for name in NAMES:
        training = [t for t in all_trades if t['candidate'] == name and t['partition'] == 'train']
        validation = [t for t in all_trades if t['candidate'] == name and t['partition'] == 'validation']
        value = metrics(validation)['mean_r']
        lines.append(f'| {name} | {len(training)} | {len(validation)} | {value:.4f} |' if value is not None
                     else f'| {name} | {len(training)} | 0 | N/A |')
    lines += ['', '*Pooled descriptive price-risk units, NOT independent samples or portfolio returns.',
              f'Skipped datasets: {len(skipped)}; inspect run.json for reasons.',
              'No winner selected. No strategy approved. Individual trades: trades.csv.',
              'Detailed instrument/timeframe metrics: summary.csv. Realized R by period: periodic.csv.',
              'Read run.json limitations before interpreting any positive result.']
    text = '\n'.join(lines)+'\n'
    (output / 'SCREENING.md').write_text(text, encoding='utf-8')
    print(text)
    print('Output:', output.resolve())


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        print(f'Screening stopped: {exc}', file=sys.stderr)
        sys.exit(1)
