# Real demo data collector

`scripts/collect_mt5_data.py` is standalone: use the existing Windows Python 3.11
virtual environment containing the official MetaTrader5 package. No bot install,
Telegram token, password argument or Algo Trading enablement is required.

Run `python collect_mt5_data.py --days 90` using that environment's Python.
Confirm the intended demo account in the terminal, then type DEMO at the prompt.
Optional `--terminal-path` selects a specific terminal executable when multiple
installations exist. All reads recheck account identity. No order API is called.
Market Watch selection is the only terminal setting changed.

The collector requests 90 calendar days, in weekly chunks, for metadata-classified
full-mode crypto candidates across M5/M15/M30/H1/H4. It exports closed, valid OHLC
bars, reported volumes/spreads, current specifications, quote snapshots, SHA-256
checksums, coverage/gap diagnostics, JSON manifest and REPORT.md. Missing intervals
are never filled. Chunk-boundary overlaps are counted; conflicting duplicates
retain the first observation and are flagged. An empty response is not proof of
complete history; review returned coverage. Research approval is always false.

No credentials or account login/server are exported; current broker symbol metadata
are included. Review before sharing. Keep data out of Git. Cancellation/failure
can leave partial files; only a completed collection produces REPORT.md. No raw
invalid/conflicting records are retained, only counts; reacquire if investigation
requires them. CSV timestamps are epoch UTC and rows are bar-open times.

Verification in the development environment: Python syntax compilation and --help
succeeded. **Windows MT5 execution of this collector is NOT VERIFIED.** No mocks,
synthetic datasets, execution tests or backtest claims were used for this addition.
User-supplied terminal outputs demonstrate standalone real demo reads on their
Windows machine, not execution of this collector or application integration.

## Offline CSV integrity audit

`scripts/analyze_mt5_data.py` uses only the Python standard library. It does not
import MT5, contact the network or alter input CSVs. Run it from ExnessDemoCheck
with the existing venv Python. It defaults to the latest completed export under
`./data`; use `--folder` to explicitly choose another.

Outputs `AUDIT.md` and `audit.json` beside the input manifest. It verifies manifest
checksums/row counts, chronological order, duplicate timestamps, finite positive
OHLC, nonnegative spread/volumes, timeframe alignment, requested closed-bar bounds,
coverage and internal gaps. Identical time+OHLC histories across symbols are flagged
separately; sharing timestamps alone is not flagged. Current bar-price ranges and
reported spread ranges are in JSON, not trading-performance statistics.

Exit 0 means no detected hard integrity failure, NOT research approval or complete
coverage. Exit 2 flags hard integrity issues or identical histories requiring review;
exit 1 means the audit could not complete. Coverage/source-quality concerns remain
listed even with exit 0. Prior report files are overwritten; CSV inputs are not.
Checksums are compared against the provided manifest and cannot authenticate the
broker source. No raw data were accessible in the development sandbox: only syntax
compilation and --help were verified here. No mocked/synthetic inputs were used.
