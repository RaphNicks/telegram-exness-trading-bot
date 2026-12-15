"""Forex-first read-only Exness demo collector. Requires official MetaTrader5 package."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

from .config import Settings
from .markets import classify, priority, exclusion
from .market_data import TIMEFRAME_SECONDS

UTC = timezone.utc


def utc(timestamp):
    return datetime.fromtimestamp(timestamp, UTC).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', type=int, default=365, help='Requested history, not guaranteed coverage (default 365 days)')
    parser.add_argument('--output', type=Path, default=Path('data'))
    parser.add_argument('--terminal-path', help='Optional exact terminal64.exe path')
    parser.add_argument('--market', choices=('forex', 'crypto'), default='forex')
    parser.add_argument('--timeframes', nargs='+', choices=('D1', 'H4', 'H1', 'M15'), default=None)
    args = parser.parse_args()
    settings = Settings.from_env()
    if not getattr(settings, args.market).enabled:
        parser.error('Requested market is disabled; enable it explicitly in its separate configuration')
    if not 1 <= args.days <= 3650:
        parser.error('--days must be between 1 and 3650')
    import MetaTrader5 as mt5

    end = datetime.now(UTC).replace(microsecond=0)
    start = end - timedelta(days=args.days)
    folder = args.output / end.strftime('exness-demo-%Y%m%dT%H%M%SZ') / args.market
    initialized = False
    try:
        initialized = mt5.initialize(**({'path': args.terminal_path} if args.terminal_path else {}))
        if not initialized:
            raise RuntimeError('MT5 initialization failed. Check the local terminal.')

        def checked_account(identity=None):
            terminal = mt5.terminal_info()
            account = mt5.account_info()
            if terminal is None or not terminal.connected or account is None:
                raise RuntimeError('Terminal/account unavailable; collection stopped.')
            if account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
                raise RuntimeError('Only DEMO accounts are allowed.')
            if 'exness' not in (account.company or '').lower():
                raise RuntimeError('Broker metadata does not identify Exness.')
            if settings.expected_login and account.login != settings.expected_login:
                raise RuntimeError('Expected demo account login mismatch')
            if settings.expected_server and account.server != settings.expected_server:
                raise RuntimeError('Expected demo account server mismatch')
            if identity is not None and (account.login, account.server) != identity:
                raise RuntimeError('Account changed during collection; stopped.')
            return account

        account = checked_account()
        identity = (account.login, account.server)
        print('Read-only Exness DEMO collection. No trading requests will be sent.')
        print('Confirm the intended demo account is selected in MT5.')
        if input('Type DEMO to continue: ').strip() != 'DEMO':
            print('Cancelled.')
            return
        checked_account(identity)
        folder.mkdir(parents=True, exist_ok=False)
        universe = mt5.symbols_get()
        if universe is None:
            raise RuntimeError('Instrument discovery failed.')
        manifest = {
            'evidence': 'ACTUAL_MT5_DEMO_EXPORT_NOT_A_BACKTEST',
            'market': args.market, 'primary_market': 'forex',
            'session_schedule_verified': False,
            'daily_completion_policy': 'Only bars preceding the latest broker D1 bar are exported',
            'source': 'Official MetaTrader5 Python API / connected Exness demo terminal',
            'collected_at_utc': end.isoformat(), 'account_currency': account.currency,
            'requested_start_utc': start.isoformat(), 'requested_end_utc': end.isoformat(),
            'time_basis': 'MT5 epoch timestamps interpreted as UTC; computer clock must be correct',
            'limitations': ['Available history may be partial or unsynchronized.',
                'Bar spread is broker-reported points, not reconstructed bid/ask ticks.',
                'Missing intervals are observations, not proven market closures.',
                'Current specifications are not historical specifications.',
                'No historical commissions, swaps or currency conversion series collected.',
                'Current full-mode universe only: survivorship bias remains.'],
            'instruments': [], 'datasets': [],
        }
        # D1 first by default; explicit selection avoids a large intraday download
        # on the resource-constrained local machine. Other research roles stay available.
        selected = args.timeframes or (('D1',) if args.market == 'forex' else getattr(settings, args.market).timeframes)
        timeframes = {name: (getattr(mt5, 'TIMEFRAME_'+name), TIMEFRAME_SECONDS[name]) for name in selected}
        summary = [f'# Actual Exness DEMO {args.market} data collection', '',
                   'Read-only export; NOT a backtest or strategy approval.', '',
                   '| Symbol | TF | Valid closed bars | Missing grid slots* | Request errors |',
                   '|---|---|---:|---:|---:|']
        for index, symbol in enumerate(sorted(universe, key=lambda item: priority(item._asdict()))):
            category = classify(symbol._asdict())
            if category.market != args.market:
                continue
            checked_account(identity)
            record = {'symbol': symbol.name, 'market': args.market, 'specifications': symbol._asdict()}
            manifest['instruments'].append(record)
            policy_exclusion = exclusion(category, symbol.name, settings)
            if policy_exclusion:
                record['exclusion'] = policy_exclusion
                continue
            if symbol.trade_mode != mt5.SYMBOL_TRADE_MODE_FULL:
                record['exclusion'] = 'Not full trading mode'
                continue
            if not mt5.symbol_select(symbol.name, True):
                record['exclusion'] = 'Market Watch selection failed'
                continue
            tick = mt5.symbol_info_tick(symbol.name)
            record['quote_snapshot'] = tick._asdict() if tick is not None else None
            record['execution_eligible'] = False
            record['note'] = 'Historical collection only; quote/session eligibility not established'
            for label, (timeframe, seconds) in timeframes.items():
                print(f'Collecting {symbol.name} {label} ...', flush=True)
                by_time, errors, duplicates, conflicts, invalid, incomplete = {}, [], 0, 0, 0, 0
                daily_current_open = None
                if label == 'D1':
                    latest = mt5.copy_rates_from(symbol.name, timeframe, end, 1)
                    if latest is None or len(latest) != 1:
                        record.setdefault('exclusions', []).append('D1 latest-bar boundary unavailable')
                        continue
                    daily_current_open = int(latest[0]['time'])
                    if daily_current_open > end.timestamp():
                        raise RuntimeError('Broker daily boundary is beyond collection cutoff')
                cursor = start
                while cursor < end:
                    checked_account(identity)
                    boundary = min(cursor + timedelta(days=30 if label in ('D1', 'H4') else 7), end)
                    rates = mt5.copy_rates_range(symbol.name, timeframe, cursor, boundary)
                    if rates is None:
                        # Codes only: avoid persisting free-form messages/account details.
                        errors.append({'start': cursor.isoformat(), 'end': boundary.isoformat(),
                                       'code': mt5.last_error()[0]})
                    else:
                        for row in rates:
                            t = int(row['time'])
                            if not start.timestamp() <= t < end.timestamp():
                                continue
                            if (label == 'D1' and t >= daily_current_open) or (label != 'D1' and t + seconds > end.timestamp()):
                                incomplete += 1
                                continue
                            values = tuple(float(row[k]) for k in ('open', 'high', 'low', 'close'))
                            o, h, l, c = values
                            if not all(math.isfinite(v) and v > 0 for v in values) or not l <= min(o, c) <= max(o, c) <= h:
                                invalid += 1
                                continue
                            item = (t, *values, int(row['tick_volume']), int(row['spread']), int(row['real_volume']))
                            if t in by_time:
                                duplicates += 1
                                if by_time[t] != item:
                                    conflicts += 1
                            else:
                                by_time[t] = item
                    cursor = boundary
                rows = [by_time[t] for t in sorted(by_time)]
                gaps = []
                for previous, current in zip(rows, rows[1:]):
                    delta = current[0] - previous[0]
                    if delta != seconds:
                        gaps.append({'after_utc': utc(previous[0]), 'before_utc': utc(current[0]),
                                     'delta_seconds': delta,
                                     'missing_grid_slots': max(0, (delta - 1) // seconds)})
                # Numeric prefix prevents broker symbol names becoming filesystem paths.
                filename = f'instrument-{index:04d}-{label}.csv'
                path = folder / filename
                with path.open('w', newline='', encoding='utf-8') as handle:
                    writer = csv.writer(handle)
                    writer.writerow(('time_epoch', 'open', 'high', 'low', 'close', 'tick_volume', 'spread_points', 'real_volume'))
                    writer.writerows(rows)
                missing = sum(g['missing_grid_slots'] for g in gaps)
                dataset = {'symbol': symbol.name, 'market': args.market, 'timeframe': label, 'file': filename,
                    'broker_latest_bar_open_utc': utc(daily_current_open) if daily_current_open is not None else None,
                    'interval_discontinuities_are_unclassified': True,
                    'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'rows': len(rows),
                    'first_bar_open_utc': utc(rows[0][0]) if rows else None,
                    'last_bar_open_utc': utc(rows[-1][0]) if rows else None,
                    'request_errors': errors, 'duplicate_rows_including_chunk_overlap': duplicates,
                    'conflicting_duplicates_first_kept': conflicts, 'invalid_ohlc_excluded': invalid,
                    'incomplete_rows_excluded': incomplete, 'gaps': gaps,
                    'leading_seconds_uncovered': max(0, rows[0][0] - start.timestamp()) if rows else None,
                    'latest_closed_bar_end_age_seconds': end.timestamp() - rows[-1][0] - seconds if rows and label != 'D1' else None,
                    'research_approved': False}
                manifest['datasets'].append(dataset)
                summary.append(f'| {symbol.name} | {label} | {len(rows)} | {missing} | {len(errors)} |')
                (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding='utf-8')
        summary += ['', '*Nominal grid slots between returned bars; may include weekend/session closures. Schedule is unverified.',
                    'Inspect manifest.json for exact requested/returned coverage, gaps, exclusions and checksums.',
                    'No gap filling, synthetic prices or automatic data-quality approval.']
        (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding='utf-8')
        (folder / 'REPORT.md').write_text('\n'.join(summary) + '\n', encoding='utf-8')
        print(f'Finished. Output: {folder.resolve()}')
        print('Share REPORT.md first. Review files before sharing; broker metadata is included.')
    finally:
        if initialized:
            mt5.shutdown()


def entrypoint():
    try:
        main()
    except KeyboardInterrupt:
        print('\nCancelled. Any existing output is partial.', file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        print(f'Collection stopped ({type(exc).__name__}). Check private configuration and terminal. Output may be partial.', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    entrypoint()
