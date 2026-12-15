# Risk management and current limits

Demo defaults: 1% equity risk/trade, 3% daily loss, 3% aggregate open risk, three total
positions, one/instrument. These are NOT live defaults. Configuration is validated
locally and requires restart; chat mutation is not implemented. No live mode or
submission path exists. The safety gate always refuses execution.

## Implemented pieces

- `risk.size_position`: pure tick-value/size-based preflight with decimal lot rounding,
  stop, spread, quote-age, count, aggregate/daily equity and margin checks. It depends
  on caller-supplied state. Its old fixture-based test suite was removed; do not cite
  historical mocked tests as current verified financial correctness.
- `broker.position_risk`: actual order_calc_profit from fresh current executable quote
  to SL for all observed positions, not just tagged ones. Unknown stop/quote/valuation
  makes total risk unknown. No trade is submitted by order_calc_profit.
- `ledger`: persists account-bound observed equity, stop-price risk, uncertain/external
  exposure and ownership/pending/absence blockers. First-observed UTC-day equity is
  explicitly not midnight equity. Breach relative to that observation latches for
  the day and does not clear on recovery/restart. Deposits/withdrawals and historical
  start-of-day baseline are not yet verified, so executable daily risk approval is blocked.
- `simulator`: independent offline modeled limits, rounding, margin including immediate
  entry costs, mark-to-market equity and daily loss latch. All conversion/cost/margin
  facts are mandatory. Historical numerical operation is NOT VERIFIED; see
  PORTFOLIO_SIMULATOR.md for assumptions and unsupported cases.

## Still required before any executable approval

Verified midnight/cashflow policy, historical and future cost handling, independently
checked valuation, reviewed ownership and account mode, current pending-order exposure,
signal provenance/expiry, account permissions, session proof, order/filling constraints,
stop/freeze distances, freshness/reservation atomicity and an approved strategy version.
No strategy component currently has an interface that bypasses the hard submit block.

Stop-based modeled risk is not a guaranteed loss cap. Gaps, liquidity, swaps, fees,
conversion changes and slippage can exceed it. Pause/emergency never remove broker
stops or close positions. Existing positions are observed, NOT actively managed.
