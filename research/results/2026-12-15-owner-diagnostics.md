# First exploratory screen: diagnostic review

Evidence: **owner-pasted output**, not independently recomputed in the development
environment. Source run: `screening-20261215T140457597074Z`; diagnostic script commit
`2052aea66f76f472ac84a3dfeff6a48cb4f50733`. These are rounded descriptive statistics
from actual exported bars with hypothetical costs, not actual executed trades.

## Pooled validation attribution

| Candidate | Trades | After spread/slippage, before commission/carry R | Assumed commission/carry R | Scenario net R |
|---|---:|---:|---:|---:|
| market_structure | 797 | -0.1732 | 0.0431 | -0.2164 |
| mean_reversion | 870 | -0.2035 | 0.0494 | -0.2529 |
| momentum_acceleration | 1052 | -0.2229 | 0.0651 | -0.2880 |
| range_fade | 10 | -0.6008 | 0.1164 | -0.7172 |
| trend_pullback | 731 | -0.1870 | 0.0506 | -0.2376 |
| volatility_breakout | 713 | -0.2754 | 0.0622 | -0.3376 |

Small arithmetic discrepancies are from reported four-decimal rounding. The actual
CSV analyzer checks decomposition before rounding. This document does not certify
that code's numerical correctness or independent agreement with broker fills.

## Validation by timeframe

| Candidate | TF | Trades | Scenario net R | Ambiguous | Gap crossings |
|---|---|---:|---:|---:|---:|
| market_structure | H1 | 35 | -0.1851 | 0 | 0 |
| market_structure | M15 | 165 | -0.1546 | 0 | 0 |
| market_structure | M30 | 78 | -0.1766 | 0 | 0 |
| market_structure | M5 | 519 | -0.2441 | 0 | 0 |
| mean_reversion | H1 | 39 | 0.1462 | 0 | 0 |
| mean_reversion | M15 | 180 | -0.2620 | 0 | 0 |
| mean_reversion | M30 | 78 | -0.0063 | 0 | 0 |
| mean_reversion | M5 | 573 | -0.3108 | 1 | 0 |
| momentum_acceleration | H1 | 48 | -0.1032 | 0 | 0 |
| momentum_acceleration | M15 | 215 | -0.3928 | 0 | 0 |
| momentum_acceleration | M30 | 132 | -0.1433 | 0 | 0 |
| momentum_acceleration | M5 | 657 | -0.2963 | 0 | 0 |
| range_fade | H1 | 0 | N/A | 0 | 0 |
| range_fade | M15 | 4 | -0.3270 | 0 | 0 |
| range_fade | M30 | 0 | N/A | 0 | 0 |
| range_fade | M5 | 6 | -0.9774 | 0 | 0 |
| trend_pullback | H1 | 35 | -0.0198 | 0 | 0 |
| trend_pullback | M15 | 144 | -0.0410 | 0 | 0 |
| trend_pullback | M30 | 70 | -0.0698 | 0 | 0 |
| trend_pullback | M5 | 482 | -0.3365 | 0 | 0 |
| volatility_breakout | H1 | 32 | -0.7217 | 0 | 0 |
| volatility_breakout | M15 | 152 | -0.1390 | 0 | 0 |
| volatility_breakout | M30 | 70 | -0.4582 | 0 | 0 |
| volatility_breakout | M5 | 459 | -0.3581 | 0 | 0 |

## Validation by instrument (all timeframes pooled)

| Candidate | Symbol | Trades | Scenario net R |
|---|---|---:|---:|
| market_structure | BTCUSDTm | 201 | -0.1425 |
| market_structure | BTCUSDm | 201 | -0.1049 |
| market_structure | ETHBTCm | 201 | -0.4678 |
| market_structure | ETHUSDm | 194 | -0.1479 |
| mean_reversion | BTCUSDTm | 224 | -0.1540 |
| mean_reversion | BTCUSDm | 224 | -0.1536 |
| mean_reversion | ETHBTCm | 214 | -0.4561 |
| mean_reversion | ETHUSDm | 208 | -0.2572 |
| momentum_acceleration | BTCUSDTm | 274 | -0.0987 |
| momentum_acceleration | BTCUSDm | 274 | -0.0999 |
| momentum_acceleration | ETHBTCm | 248 | -0.6353 |
| momentum_acceleration | ETHUSDm | 256 | -0.3556 |
| range_fade | BTCUSDTm | 1 | -1.0740 |
| range_fade | BTCUSDm | 1 | -1.0740 |
| range_fade | ETHBTCm | 6 | -0.7470 |
| range_fade | ETHUSDm | 2 | -0.2711 |
| trend_pullback | BTCUSDTm | 176 | -0.0773 |
| trend_pullback | BTCUSDm | 176 | -0.0631 |
| trend_pullback | ETHBTCm | 203 | -0.6165 |
| trend_pullback | ETHUSDm | 176 | -0.1352 |
| volatility_breakout | BTCUSDTm | 191 | -0.1985 |
| volatility_breakout | BTCUSDm | 191 | -0.1983 |
| volatility_breakout | ETHBTCm | 153 | -0.7491 |
| volatility_breakout | ETHUSDm | 178 | -0.2824 |

Owner reported zero validation gap crossings and one ambiguous stop/target trade:
mean reversion / M5 / ETHBTCm. This does not prove stop/target ambiguity or gap
handling is harmless generally; it describes only these scored validation trades.

## Decision and boundaries

1. **No candidate approved.** Keep the execution gate closed; do not select the
   least-negative candidate. No final-test evaluation is justified by this round.
2. Assumed commission/carry alone cannot explain the pooled negatives: the
   after-spread/slippage, before-fee metric is already negative for all six. This
   does NOT establish a negative cost-free signal edge; spread/slippage remain.
3. Every candidate/instrument aggregate shown is negative. ETHBTCm has the most
   negative instrument aggregate for each candidate. That is descriptive, not a
   reason to drop it and relabel the remaining sample as fresh validation.
4. H1 mean reversion (+0.1462R, 39 trades) is the only positive timeframe aggregate
   shown. It was found after examining many cells, across correlated instruments,
   on roughly 12 validation days. Do not promote it or infer statistical confidence.
5. M5 is negative for all candidates, but changing timeframe selection based on
   these results would itself be a new, post-selection hypothesis.
6. No confidence intervals, significance, robustness or statistical rejection of
   all possible strategy families can be established from the supplied aggregates.
7. Final test interval remains reserved. No parameter or cost changes were made
   to rescue results. Future hypotheses require a registered rationale and new
   confirmation evidence, not repeated reuse of this validation sample.

## Next engineering/research gates

- Review simulator arithmetic and edge cases against real-data trace exports and
  broker facts. No mock data or simulated broker response is needed for those checks.
- Collect verified instrument cost/rollover specifications and more actual history
  or newly accumulated forward data. Never assume terminal history limits are the
  sole cause of unreturned earlier dates.
- Implement the missing broker-aware simulation and ledger components: account-
  currency sizing, tick/volume/stops grids, margin, historical conversion and
  portfolio/external exposure. These do not require a profitable strategy to exist.
- Validate each actual MT5/Telegram integration separately. Research scripts running
  on the owner laptop do not verify the backend app, trade execution or deployment.

No additional owner command is required to close this exploratory research round.
