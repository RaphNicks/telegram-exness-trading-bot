# Backtesting status and contract

A dedicated simulator is **not implemented**. There are no actual historical Exness
results or generated trading CSV reports. Test fixtures are software tests only.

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
