"""Offline audit of actual collector CSVs. No MT5 connection, simulation or trading."""
import argparse
import csv
from datetime import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import sys

SECONDS = {'D1': 86400, 'M5': 300, 'M15': 900, 'M30': 1800, 'H1': 3600, 'H4': 14400}
FIELDS = ['time_epoch', 'open', 'high', 'low', 'close', 'tick_volume', 'spread_points', 'real_volume']


def epoch(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError('Manifest timestamps must be timezone-aware')
    return dt.timestamp()


def audit(folder):
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('evidence') != 'ACTUAL_MT5_DEMO_EXPORT_NOT_A_BACKTEST':
        raise ValueError('Unsupported manifest evidence type')
    start, end = epoch(manifest['requested_start_utc']), epoch(manifest['requested_end_utc'])
    if start >= end:
        raise ValueError('Invalid requested interval')
    market = manifest.get('market', 'legacy_crypto')
    if market not in ('forex', 'crypto', 'legacy_crypto'):
        raise ValueError('Unsupported or ambiguous market provenance')
    results, fingerprints = [], {}
    for dataset in manifest['datasets']:
        tf = dataset['timeframe']
        seconds = SECONDS[tf]
        relative = Path(dataset['file'])
        path = (folder / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(folder.resolve()):
            raise ValueError('Dataset path escapes export folder')
        raw = path.read_bytes()
        checksum_ok = hashlib.sha256(raw).hexdigest() == dataset['sha256']
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8')))
        if reader.fieldnames != FIELDS:
            raise ValueError(f'Unexpected CSV header: {relative.name}')
        count = invalid = unordered = gaps = missing = off_grid = 0
        first = last = previous = None
        minimum = maximum = None
        spread_min = spread_max = None
        digest = hashlib.sha256()
        for row in reader:
            count += 1
            try:
                t = int(row['time_epoch'])
                o, h, l, c = [float(row[key]) for key in ('open', 'high', 'low', 'close')]
                tick_volume, spread, real_volume = [int(row[key]) for key in ('tick_volume', 'spread_points', 'real_volume')]
                valid = (all(math.isfinite(v) and v > 0 for v in (o, h, l, c))
                         and l <= min(o, c) <= max(o, c) <= h
                         and min(tick_volume, spread, real_volume) >= 0
                         and start <= t < end)
                if tf == 'D1':
                    boundary = dataset.get('broker_latest_bar_open_utc')
                    valid = valid and boundary is not None and t < epoch(boundary)
                else:
                    valid = valid and t + seconds <= end
                if not valid:
                    invalid += 1
                    continue
            except (ValueError, TypeError, OverflowError):
                invalid += 1
                continue
            if first is None:
                first = t
            if previous is not None:
                delta = t - previous
                if delta <= 0:
                    unordered += 1
                elif delta != seconds:
                    gaps += 1
                    missing += max(0, (delta - 1) // seconds)
            # Forex bar anchors follow broker sessions, not universal UTC multiples.
            if t % (60 if market == 'forex' else seconds):
                off_grid += 1
            previous = last = t
            minimum = l if minimum is None else min(minimum, l)
            maximum = h if maximum is None else max(maximum, h)
            spread_min = spread if spread_min is None else min(spread_min, spread)
            spread_max = spread if spread_max is None else max(spread_max, spread)
            digest.update(f'{t},{o.hex()},{h.hex()},{l.hex()},{c.hex()}\n'.encode())
        concerns = []
        if not checksum_ok:
            concerns.append('CHECKSUM MISMATCH')
        if count != dataset['rows']:
            concerns.append('MANIFEST ROW COUNT MISMATCH')
        if invalid or unordered or off_grid or not count:
            concerns.append('BAR INTEGRITY FAILURE')
        if dataset.get('request_errors'):
            concerns.append('COLLECTION REQUEST ERRORS')
        if dataset.get('conflicting_duplicates_first_kept', 0):
            concerns.append('CONFLICTING SOURCE DUPLICATES')
        if dataset.get('invalid_ohlc_excluded', 0):
            concerns.append('SOURCE OHLC EXCLUDED')
        if market == 'forex' and gaps:
            concerns.append('INTERVAL DISCONTINUITIES: SESSION SCHEDULE UNVERIFIED')
        if first is not None and first - start > seconds:
            concerns.append('PARTIAL LEADING COVERAGE')
        result = {'symbol': dataset['symbol'], 'market': market, 'timeframe': tf, 'rows': count,
                  'checksum_ok': checksum_ok, 'invalid_rows': invalid, 'unordered_or_duplicate': unordered,
                  'off_grid_rows': off_grid, 'gap_intervals': gaps, 'missing_grid_slots': missing,
                  'span_days': (last + seconds - first) / 86400 if first is not None else None,
                  'leading_uncovered_days': max(0, first - start) / 86400 if first is not None else None,
                  'trailing_seconds': end - last - seconds if last is not None else None,
                  'price_min': minimum, 'price_max': maximum,
                  'spread_points_min': spread_min, 'spread_points_max': spread_max,
                  'concerns': concerns, 'research_approved': False}
        results.append(result)
        # Same time grid is normal; identical time AND OHLC payloads merit investigation.
        if count and not invalid and not unordered:
            fingerprints.setdefault((tf, digest.hexdigest()), []).append(dataset['symbol'])
    identical = [{'timeframe': tf, 'symbols': names} for (tf, _), names in fingerprints.items() if len(names) > 1]
    report = {'evidence': 'OFFLINE_AUDIT_OF_OWNER_COLLECTED_DATA',
              'market': market, 'session_schedule_verified': False,
              'source_manifest_sha256': hashlib.sha256((folder / 'manifest.json').read_bytes()).hexdigest(),
              'requested_days': (end - start) / 86400, 'datasets': results,
              'identical_time_ohlc_histories': identical, 'research_approved': False,
              'limitations': ['Checksums detect changes relative to manifest, not broker authenticity.',
                             'No independent broker verification or backtest performed.',
                             'Spread points are not historical tick-level execution costs.',
                             'Audit covers exported valid rows; discarded source records cannot be recovered.']}
    lines = ['# Local CSV audit — not a backtest', '',
             f'Market: {market} (not pooled with other markets)',
             f'Requested days: {report["requested_days"]:.2f}',
             'Nominal missing slots may include market closures; broker schedule not verified.', '',
             '| Symbol | TF | Rows | SHA OK | Span days | Missing slots | Invalid/order/grid |',
             '|---|---|---:|---|---:|---:|---|']
    for r in results:
        span = f'{r["span_days"]:.2f}' if r['span_days'] is not None else 'N/A'
        lines.append(f'| {r["symbol"]} | {r["timeframe"]} | {r["rows"]} | {r["checksum_ok"]} | {span} | {r["missing_grid_slots"]} | {r["invalid_rows"]}/{r["unordered_or_duplicate"]}/{r["off_grid_rows"]} |')
    lines += ['', '## Concerns']
    for r in results:
        if r['concerns']:
            lines.append(f'- {r["symbol"]} {r["timeframe"]}: ' + '; '.join(r['concerns']))
    lines += ['', 'Identical time+OHLC histories: ' + (json.dumps(identical) if identical else 'none found'),
              '', 'All research approvals remain FALSE. See audit.json for details.',
              'No simulation, strategy selection or order execution was performed.']
    (folder / 'audit.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    text = '\n'.join(lines) + '\n'
    (folder / 'AUDIT.md').write_text(text, encoding='utf-8')
    print(text)
    return 2 if any(not r['checksum_ok'] or r['invalid_rows'] or r['unordered_or_duplicate'] or r['off_grid_rows'] or not r['rows'] or 'MANIFEST ROW COUNT MISMATCH' in r['concerns'] for r in results) or identical or not results else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, help='Exact completed collector folder; defaults to latest completed in ./data')
    args = parser.parse_args()
    folder = args.folder
    if folder is None:
        candidates = sorted(p.parent for p in Path('data').glob('exness-demo-*/forex/REPORT.md'))
        if not candidates:
            parser.error('No completed Forex export found in ./data; use --folder explicitly for legacy/crypto')
        folder = candidates[-1]
    return audit(folder)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'Audit stopped: {exc}', file=sys.stderr)
        sys.exit(1)
