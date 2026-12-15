# Independent strategy research register

**2026-12-15: protocol drafted; no empirical research runs performed.**
No actual Exness history is available in this environment. No candidate is selected,
accepted, rejected on performance grounds or implemented as an execution strategy.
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

Datasets: **none**. Backtests: **none**. Forward tests: **none**. Live tests: prohibited.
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
and important differences from a full account simulator. No empirical screening
results are available yet. H4 is skipped at fewer than 1000 bars. Only train and
validation are scored; the final 20% remains reserved. All scenarios require explicit
hypothetical cost inputs; no verified cost-adjusted edge or strategy approval exists.
The earlier "Datasets: none" statement records the initial state in this development
environment, not the subsequent owner-reported laptop collection.
