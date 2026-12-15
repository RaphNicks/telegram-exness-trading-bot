# Backtesting status and contract

A complete broker-aware account simulator is **not implemented**. The narrower
exploratory real-bar screen now exports simulated trades and price-risk R reports.
The owner reported negative pooled validation mean R for all six candidates under
hypothetical costs; see research/STRATEGY_RESEARCH.md. These are not independently
recomputed or verified account-currency performance results.

Implementation must follow the [research protocol](../research/STRATEGY_RESEARCH.md):
versioned manifests, next-bar executable-side entries, adverse gap/stop treatment,
commission/swap/slippage, broker specifications, currency conversion, chronological
splits and reproducible candidate configuration hashes. Reject unknown cost fields
rather than silently assuming they are zero in claimed realistic results.

Planned trade CSV fields: dataset/strategy hash, symbol, timeframe, side, signal/entry/
exit UTC, executable entry/exit, stop/target, size, spread, commission, swap, slippage,
gross/net account-currency P&L, R multiple, exit reason and ambiguity flag.
Daily/monthly exports must include start/end equity, realized/unrealized attribution,
net costs and drawdown. Markdown reports must label evidence as ACTUAL HISTORICAL,
SYNTHETIC SOFTWARE FIXTURE, DEMO FORWARD, or LIVE (prohibited in development).

## Exploratory screen added later

A narrower real-bar research screen is now implemented in
`scripts/screen_mt5_strategies.py`. It is not the complete simulator described above.
See [EXPLORATORY_SCREENING.md](EXPLORATORY_SCREENING.md) for price-risk R units,
explicit hypothetical costs, reserved test interval and omissions. Owner-reported empirical screening results are recorded in the research register;
no trading strategy is selected.


## Strict portfolio interface added

`exness_bot.simulator` and `exness_bot.simulation_cli` now implement an offline
account-currency linear-contract portfolio model with mandatory source-linked
execution/FX/margin/cost facts. See [PORTFOLIO_SIMULATOR.md](PORTFOLIO_SIMULATOR.md).
This is not the complete VERIFIED simulator required for acceptance: numerical
execution on enriched real inputs, historical fact acquisition, trace verification,
mixed-timeframe portfolios and actual broker stopout modeling remain outstanding.
No new results or strategy promotion are claimed. The original full acceptance
contract above remains unmet.
