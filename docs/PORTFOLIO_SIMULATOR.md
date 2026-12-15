# Strict portfolio simulation — implemented, numerical execution NOT VERIFIED

## Why a second simulator interface?

The standalone six-candidate screen is intentionally price-risk R research. It does
not size actual lots or value an account. The new `exness_bot.simulator` engine and
`exness_bot.simulation_cli` interface implement a narrower, explicit historical-fact
contract for account-currency portfolio simulation. They do NOT turn current broker
specifications into historical facts or approve a strategy. No empirical run has
been made: required historical inputs are unavailable here. No synthetic market
fixtures or mocked broker responses were used to claim verification.

The current engine supports LINEAR_CONTRACT P&L only. Nonlinear/futures/other MT5
calculation modes require a separate validated model; never label them linear just
to obtain a result. Support for an actual Exness instrument's historical valuation
mode is NOT VERIFIED by current terminal metadata or by this engine existing.

## Explicit input contract

`exness-simulate --describe-input` (or `python -m exness_bot.simulation_cli
--describe-input`) prints required CSV and JSON field names, not example market data.
A bundle JSON names:

- Evidence label: `ACTUAL_HISTORICAL_FACTS` or
  `ACTUAL_BARS_WITH_ASSUMED_EXECUTION_FACTS`. Labels are supplied claims, not authenticated
  by this application; reports set `facts_independently_verified` to false.
- `valuation_model`: LINEAR_CONTRACT, account currency, initial equity and its source.
  Research starting capital must be explicitly supplied; no balance is assumed.
- Evaluation start/end UTC and reserved-test start UTC. End must not pass the declared
  test boundary. The original research split must be supplied honestly; this tool
  cannot independently prove it was registered before inspecting data.
- Original source exports (symbol, CSV path, SHA256 and point size), execution CSV,
  proposal CSV, and strategy source file/hash. Paths must remain in the bundle folder.

Every execution row needs actual bid OHLC, interval, symbol, bar spread in price units,
tick/contract/volume/stop constraints, account-currency margin/lot, entry/close profit-
currency conversion, conservative intrabar conversion bounds, commission per lot per
side, signed rollover/carry adjustment THIS bar, explicit adverse slippage and extra
future-cost reserve. `facts_source` must document its provenance/assumptions. Input
fields are mandatory, including explicit zero fees; no zero-cost defaults exist.
The source OHLC/spread must match referenced market CSV rows and checksums.

Conversion rates are account-currency units per profit-currency unit. If both currencies
are the same, parity still needs an explicitly documented input, not a symbol-name guess.
Current broker account-currency tick value is not a substitute for historical conversion.
Costs/margin sources must be documented for their effective intervals, not copied
blindly from the current symbol snapshot. FX bid/ask direction and intrabar uncertainty
must be reflected conservatively in supplied rates/bounds; the engine does not fetch FX.

Proposal rows contain ID, symbol, signal bar open/close, entry time, side, SL, TP and
maximum holding bars. Entry must follow the preceding observed closed bar exactly.
Duplicate proposal IDs or proposals outside the interval are rejected. The source-code
hash identifies a generator, but timestamps/hash alone do NOT prove its signals are
free from look-ahead or reproducibly derived. A registered, reviewed generator and
trace verification are still necessary. No automatic generator/bundle-enrichment
pipeline is implemented for this strict interface yet.

## Chronology and risk

- Multiple synchronized symbols on ONE timeframe per portfolio run; M5/M15/M30/H1/H4
  can be evaluated in separate runs. Mixed-timeframe portfolios are not implemented.
- Missing/duplicate/out-of-order symbol frames are refused before simulation. In
  particular, the four known M5 missing slots will block an uninterrupted strict run.
  Obtain real missing observations or define disclosed separate research intervals;
  never insert flat synthetic bars or silently liquidate at a hindsight pre-gap close.
- Completed source signals enter next open. All symbols' current opens are known,
  but current high/low/close outcomes are not used to size entries. Entry order for
  simultaneous proposals is deterministic by symbol and ID, not by future return.
- Entry/exit slippage is adverse, fills round adversely to tick grid, SL/TP must be
  grid-aligned, stops must be on valid sides and meet supplied minimum distances.
- Volumes round down to broker steps and respect min/max. Inputs with minimum volume
  not aligned to the supported zero-origin step grid are refused, not guessed.
- Initial modeled loss includes stop-fill slippage/grid rounding, both commissions,
  conservative conversion and extra future-cost reserve. Per-trade, aggregate price
  risk, margin after immediate entry costs, count, one-position-per-symbol and spread
  constraints are checked. Defaults are demo research limits from validated Settings.
- Mark-to-market account equity drives sizing. Entry commissions debit cash; recorded
  carry cash adjustments apply once on their bar to positions already held at open.
  No swap schedule is invented; supplying the correct rollover/cashflow series is
  mandatory. Exact event ordering inside a rollover bar remains a modeling limitation.
- Daily loss latches at observed opens/closes for the UTC day, relative to its first
  modeled open equity. Intrabar limit crossing and missing exact midnight equity
  cannot be reconstructed from these bars. It blocks new entries, does not force close.

## Exits and reports

Long exits use bid, shorts modeled ask (bar spread constant intrabar). Stop gaps fill
adversely at open; target gaps have no favorable improvement. Stop wins an ambiguous
bar. Holding-limit and predeclared end-of-interval exits use the executable close.
Record timestamps are bar labels, not exact intrabar fill times. Conservative conversion
bounds value intrabar exits; close exits use supplied close conversion.

Margin deficits are flagged; there is NO verified broker stopout/liquidation model.
Contract-size changes while holding are refused. Changes in other specifications
are taken from supplied per-bar facts, not a guarantee of broker acceptance of a
historical modification. No stop modifications/partials/trailing are implemented.

Unique output folder contains trades.csv, equity.csv, rejections.csv, periods.csv,
summary.json and REPORT.md. Reports record modeled account-currency expectancy,
profit factor (undefined without losses), win rate, average wins/losses, bar-close
floating-equity drawdown and daily/monthly equity changes. These are simulation
statistics, not actual demo/live account performance. Drawdown misses intrabar
excursions. Hashes identify source files, generator, execution/proposal inputs and
engine. Strategy approval remains false regardless of results.

## Actual verification and blockers

Performed: syntax compilation, CLI help/schema display, rejection of missing bundle.
NOT performed: numerical run on real enriched historical inputs, independent trace
comparison, actual cost provenance verification, or execution integration. No numeric
correctness or complete production-backtester acceptance is claimed. The existing
58-day CSVs alone are insufficient to construct an honest verified-facts bundle.
Do not ask the owner to manufacture those missing fields or rerun the held-out test.
