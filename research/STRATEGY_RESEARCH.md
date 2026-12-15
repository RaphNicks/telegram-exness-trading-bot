# Independent strategy research register

**2026-12-15: initial exploratory results received from the owner’s Windows run.**
All six candidates have negative pooled validation mean R under the stated modeled
costs. None is approved. Raw Exness CSVs remain on the owner’s laptop, not in this
environment. These results are not a complete broker-aware account backtest.
The previous CryptoFlow strategy was neither imported nor inspected.

## Pre-registered initial hypotheses (research specifications only)

Use closed bars only; enter at next bar's executable side, never the signal close.
Indicators below use only prior/current completed bars; trailing thresholds at
bar t use values through t-1. Initial constants are hypotheses, not optimized rules.
Investigate M5/M15/M30/H1/H4 independently and record every trial.

| Hypothesis | Entry | Initial stop / target | Time exit & invalidation |
|---|---|---|---|
| Trend pullback | Long: 50-bar SMA rising over 5 bars, close above SMA, prior bar closed below its 10-SMA, latest close crosses above 10-SMA; reverse for short | 2 x 14-bar ATR / 3 x ATR, fixed from entry | Exit after 24 bars; invalidate without sufficient warmup or under excessive spread |
| Volatility breakout | Close exceeds prior 20-bar high (short below low) and true range exceeds prior 20-bar median true range x 1.5 | 1.5 x ATR / 3 x ATR | 16 bars; invalidate during missing data or unverified session |
| Range fade | Prior 40-bar range width < 4 x ATR; close in bottom 10% and closes above previous close; reverse at top | 1 x ATR / fixed midpoint of prior range | 12 bars; invalidate if target is behind entry or range breaks |
| Momentum acceleration | 6-bar return has same sign as 12-bar return, magnitude exceeds absolute 12-bar return; both exceed 1 ATR / price | 1.5 x ATR / 2.5 x ATR | 12 bars; invalidate if gap exceeds stop distance |
| Mean reversion | Close-to-20-SMA deviation exceeds 2.5 prior 20-bar standard deviations; fade deviation | 2 x ATR / fixed SMA at signal | 8 bars; invalidate if standard deviation is zero or target behind entry |
| Market structure | Breakout above last confirmed pivot high; pivot requires 2 bars each side and is usable only after confirmation; reverse for short | Last confirmed opposing pivot / 2R | 24 bars; invalidate if pivot stop is on wrong side or exceeds 4 ATR |

All candidates: no stacking, no martingale, no trailing/partial exit initially,
one position per symbol, no new entry if required metadata or costs are unknown.
Precise session, ambiguity and cost assumptions must be implemented and tested
before these specifications become runnable strategies.

## Data requirements

Acquire directly from the owner's Exness demo MT5 terminal. Manifest must include:
source broker/server, anonymized account environment, exact symbol/suffix, UTC
extraction interval, timeframe, row count, first/last timestamp, gaps, duplicates,
incomplete candle exclusions, symbol specifications and extraction timestamp.
Raw inputs require cryptographic hashes. Keep datasets outside Git in ignored
`data/`. Capture spread/ticks where available; bar-only history may not resolve
intrabar stop/target order or reconstruct true executable prices.

Record universe changes and delistings. Today's discoverable universe alone is
survivorship-biased; disclose unavailable former instruments instead of assuming
complete coverage. No exchange-feed substitutions.

## Evaluation plan

- Chronological 60/20/20 train/validation/test split; freeze rules before test use.
- Purge at least the maximum holding period across boundaries; warmup may use
  earlier prices but cannot leak labels/outcomes. Prevent overlapping-trade leakage.
- Walk-forward analysis across instruments and independently defined volatility/
  trend regimes. No random train/test split of bars.
- Explicit side-aware bid/ask execution, commission, swaps, slippage and gaps;
  adverse stop-first treatment if bar-only data cannot resolve competing exits.
- Respect tick grid, volume, margin and stop constraints; use historical currency
  conversion or reject unsupported account-currency valuation.
- Report every trial and parameter variation to expose selection bias.
- Export individual trades, daily/monthly returns and Markdown summaries.
- Metrics: expectancy, PF (undefined if no losses), drawdown, win rate, mean wins/
  losses, R distribution, frequency, costs, instrument/regime breakdown and OOS.
- Bootstrap uncertainty should use dependent blocks, not IID trade assumptions.

## Selection gate

Before inspecting test results, register acceptable drawdown, minimum independent
sample coverage and uncertainty thresholds appropriate to available history.
Positive net expectancy alone is insufficient. Require cost-stress robustness,
parameter-neighbour stability and independent demo forward evidence. If no candidate
passes, keep entries disabled. Never relax thresholds merely to select a winner.

## Results / limitations

Raw datasets in this environment: **none**. Owner-reported exports: **20**.
Owner-reported exploratory screens: **one scenario**, plus existing-trade diagnostics.
Complete broker-aware account backtests: **none**. Forward tests: **none**. Live tests: prohibited.
Open questions: usable history length, crypto metadata quality, session detection,
historical spreads/swaps/commissions, currency conversion, gap execution, netting
account ownership, and availability of tick data. No empirical edge is established.

## Implementation update: exploratory screen

The owner-reported real collection covers about 58.25 days (October 18–December 15,
2026) across four currently full-mode crypto symbols; requested earlier coverage
was unreturned. Reported local audit found matching checksums, no invalid/order/grid
rows and no identical price histories. Four internal M5 slots per symbol were missing.
These are owner-reported audit outputs; raw data have not been independently read here.

`scripts/screen_mt5_strategies.py` now implements fixed exploratory versions of all
six hypotheses. See docs/EXPLORATORY_SCREENING.md for exact conventions, exclusions
and important differences from a full account simulator. Owner-reported results
and their limitations are recorded below. H4 is skipped at fewer than 1000 bars. Only train and
validation are scored; the final 20% remains reserved. All scenarios require explicit
hypothetical cost inputs; no verified cost-adjusted edge or strategy approval exists.
Raw CSVs remain on the owner’s laptop; no independent recomputation occurred here.


## First exploratory outcome — no candidate approved

Owner-reported run `screening-20261215T140457597074Z`, using script commit
`6a611983c5dfc6694e7f5ab46b7dc432ed20fe0a`:

| Candidate | Train trades | Validation trades | Validation mean scenario R |
|---|---:|---:|---:|
| Trend pullback | 2341 | 731 | -0.2376 |
| Volatility breakout | 2195 | 713 | -0.3376 |
| Range fade | 25 | 10 | -0.7172 |
| Momentum acceleration | 3332 | 1052 | -0.2880 |
| Mean reversion | 2617 | 870 | -0.2529 |
| Market structure | 2416 | 797 | -0.2164 |

Train: October 18 07:50 UTC–November 22 06:08 UTC, 2026. Validation:
November 22 06:08 UTC–December 3 21:34 UTC. Final 20% remains reserved, unscored.
Scenario: spread from bars, slippage 2 bps/side, commission 1 bp/side, adverse
carry 1 bp/day. These are NOT confirmed broker costs. Metrics are pooled across
correlated instruments and timeframes; counts are not independent sample sizes.
Range fade has only ten validation trades and cannot support a stable estimate.

Decision: none advances to trading or final test. Negative results under this
scenario do not prove that every individual market/timeframe or all future rules
must lose. They provide no basis to choose a winner or relax assumptions until
something looks profitable. No strategy parameter has been changed after this run.

Next: descriptive timeframe/instrument and modeled-fee attribution from the SAME
saved trades, implementation review, and verified historical cost/coverage evidence.
This is diagnosis, not optimization. Even a positive subgroup is exploratory and
would need separately registered confirmation on new data. Reusing validation for
selection consumes that sample; the final interval must not become a tuning tool.

Machine-readable transcription: results/2026-12-15-owner-screening.json. All results
above are owner-reported rounded summaries, not independently recomputed here.


## Diagnostic review received — research round closed without promotion

See [full owner-reported diagnostics](results/2026-12-15-owner-diagnostics.md).
All six pooled validation outcomes are negative even before assumed commission/
carry, while still including spread/slippage. Every candidate/instrument aggregate
is negative. H1 mean reversion is the only positive timeframe aggregate shown
(+0.1462R, 39 trades); it is post-selection, small and correlated evidence, not an
approved strategy. Only one ambiguous validation trade and no validation gap
crossings were reported; no raw traces were independently inspected here.

No candidate advances; no final-test run, strategy parameter change or cost change
is authorized by these observations. Further work must improve verified costs,
real-data coverage and broker-aware simulation, not tune until validation is green.
There is no need for another owner-run diagnostic to close this research round.
