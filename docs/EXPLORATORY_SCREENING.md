# Exploratory real-bar strategy screening

`scripts/screen_mt5_strategies.py` is a standalone, standard-library-only research
screen, not a full broker-aware backtesting engine or an approved trading strategy.
It reads the owner's actual collected CSVs. No generated prices, MT5 connection,
orders, Telegram interaction or account login is involved.

## Required inputs and invocation

Run from ExnessDemoCheck using the existing Python environment. It automatically
selects the newest audited export under `data/`, or accepts `--folder` explicitly.
A current audit.json must match the manifest hash; CSV hashes are rechecked.

All three scenario cost flags are mandatory. Example **hypothetical assumptions**:

```
python screen_mt5_strategies.py --commission-bps-per-side 1 --slippage-bps-per-side 2 --carry-bps-per-day 1
```

These are NOT verified Exness charges. One basis point is 0.01% of price/notional.
Do not present the resulting net R as verified after-cost broker performance.
Actual future approval requires historical cost/specification evidence. No execution
or empirical correctness test has been run here: raw user data remain on Windows.
Only syntax compilation, help and code review were performed in this environment;
no mocks or synthetic fixtures were used for this addition.

## Fixed candidates

Implements the six pre-registered hypotheses from research/STRATEGY_RESEARCH.md:
trend pullback, volatility breakout, range fade, momentum acceleration, mean
reversion, market structure. It does not import prior CryptoFlow trading rules.
SMA is arithmetic, ATR is a simple mean of 14 true ranges (not Wilder smoothing),
standard deviation uses the population formula. All features use completed bars.
Trend SMA50 slope is a five-bar comparison. Breakout channel/median TR excludes
the signal bar. Range bounds exclude the signal bar. Mean-reversion SMA20 includes
the signal bar while volatility is from the previous 20 closes. Confirmed pivots
use strict inequalities and become available two bars after the pivot; structure
entries require a crossing. Features warm up 55 consecutive bars and reset after gaps.
Only one fixed parameter set is used per candidate; no parameter search occurs.

## Simulation conventions and limitations

- >=1000 bars required per dataset; fewer bars are skipped (including current H4).
- Only metadata-declared BID charts (MT5 chart_mode 0) supported.
- Fixed common-calendar 60/20/20 split across included datasets. Only train and
  validation are scored; final 20% is reserved, not a validation tuning source.
- 24-bar maximum-hold purge plus one bar at each partition end. No position spans
  partitions. Past prices may warm validation features without future labels.
- Enter next bar's bid open for shorts or modeled ask open for longs, plus adverse
  entry slippage. No signal-close fills, stacking, trailing or partial exits.
- Long exits use bid OHLC. Short exits approximate ask OHLC using the bar's spread
  points times current symbol point. Intrabar spread variation is unknown.
- Stops fixed from entry (or confirmed pivot), targets fixed at entry/signal. Reject
  wrong-side/nonpositive stops or targets and spreads above 0.2% at entry.
- Stop gaps fill at adverse executable open. Favorable target gaps receive no price
  improvement. If stop and target are both touched with neither crossed at open,
  stop wins. Missing-interval crossings and ambiguous trades are flagged.
- Time exits use the holding-limit bar's modeled executable close. No new signal
  from a bar during an existing trade is traded. Rare unobservable boundary exits
  are excluded, not fabricated; this limitation must be reviewed if gaps expand.
- Slippage applies adversely on both sides; commissions apply to entry+exit price.
  Carry is a fixed adverse notional charge prorated through exit bar end, NOT broker
  swaps or a verified rollover schedule. No commission minimums are modeled.
- Metrics are per-unit-price-risk R, NOT USD, lot-sized P&L or equity returns.
  No margin, historical currency conversion, lot/tick-grid validation, stop/freeze
  levels, portfolio exposure, session calendar, swaps or broker fills are verified.
- Price-risk drawdown uses closed trades only and misses intratrade floating losses.
  Instrument correlation and multiple testing prohibit treating pooled trades as
  independent evidence. The 58-day sample is exploratory only.

## Outputs

A unique `screening-*` subfolder contains `run.json`, `SCREENING.md` and `summary.csv`.
If any trades occur, `trades.csv` and `periodic.csv` hold detailed trade outcomes and
realized R grouped by exit-bar day/month. Period labels are not exact fill timestamps
or marked-to-market daily returns. No-trade cases show N/A expectancy, not zero edge.
PF is undefined when there are no losing trades. run.json hashes the source manifest
and script and records every candidate, scenario assumption, split and skip reason.

No winner is selected, no test results are exposed and strategy approval is always
false. The production acceptance requirements remain unmet even if every candidate
has positive exploratory validation performance.

## Existing-run diagnostics

`scripts/diagnose_mt5_screen.py` reads existing run.json and trades.csv only; it
neither regenerates signals nor reads reserved-test bars. Default is the latest
saved run, or choose `--run`. It verifies trade counts, per-cell net sums and fee
arithmetic against saved summaries before reporting. It writes DIAGNOSTICS.md,
diagnostics.csv and diagnostics.json without changing original simulation files.
Hashes identify the source files but are not independent proof of broker provenance.

The report includes ALL validation timeframe and symbol groups, not a winner list.
Its pre-fee measure still includes spread and slippage: these cannot be separately
attributed from the current trade export. Commission/carry are modeled assumptions,
not actual broker expenses. Train and validation groups are both saved in JSON/CSV.
Fewer-than-30 flags are warnings, not a minimum sample sufficiency test. Positive
cells are not permission to tune a strategy on this validation sample. No final-test
metrics are computed. No-trade groups are retained as N/A rather than dropped.

Only syntax/help were checked in the development environment; actual execution on
the owner's saved trades is pending. No mock/synthetic records were used.
