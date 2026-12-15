# Forex strategy research — first independent baselines

Status: A1/A2 research event generators implemented; NOT validated against actual
Exness Forex history. No approved strategy, backtest performance, order submission,
position management or change to execution locks is implied.

## Inspecting parameters

Run `python -m exness_bot.cli strategies` from the installed environment. Defaults
are packaged in `src/exness_bot/strategies/forex_parameters.json`; `/settings`
also exposes the catalog and defaults to the authorized Telegram owner.
Parameters are immutable per strategy instance and included in event identity.
Research timeframes remain D1, H4, H1, M15, with separate evaluations/results.

## Source principles and explicit interpretations

The supplied manual is the strategy foundation, not a claim of profitability.

* A1 source principle: completed-bar EMA50/100 crossover. Implemented crossing
  uses previous fast <= slow and current fast > slow for buys; inverse for sells.
  EMA uses an initial period SMA seed, then alpha 2/(period+1).
* A1 independent exit variants: opposite crossover (default), or a completed
  close on the opposite side of slow EMA. Both expose initial ATR stop distance.
  The latter is an engineering interpretation of trend exit, not an attributed
  author rule. Optional longer EMA filter, including EMA200, is a separate
  experiment and defaults OFF. A filter cannot suppress an opposite exit.
* A2 source principle: preceding 100-bar close channel entry and preceding
  50-bar exit. The signal candle is excluded from BOTH channels. Equality with
  the prior boundary qualifies in this implementation; this is an explicit
  engineering choice to test, not a universal breakout definition. A zero-width
  entry channel produces no entry. Separate high/low channel-reference variants
  still require a completed CLOSE at the boundary, not intrabar touch execution.
* TR uses max(high-low, abs(high-previous close), abs(low-previous close)); first
  TR is high-low. ATR seeds from the first period TRs, then Wilder smoothing.
  ATR14 x 2 initial distance is an EXPERIMENTAL engineering parameter. It is not
  broker-validated sizing, a stop price, a trailing stop, or approval to risk money.
* Shared confirmed swings use strict extrema with left/right confirmation;
  their availability is the rightmost confirming candle close. Ties are not
  swings. Structure regime uses the last two confirmed highs and lows; it is an
  experimental descriptive feature, not a selected strategy or indicator vote.

## Timing, identity and boundaries

Candle inputs require explicit open/close availability times. Only candles closed
at the evaluation cutoff are used. No nominal D1 duration or UTC-midnight boundary
is inferred here. The data adapter must establish actual broker candle completion;
this engine does not authenticate input timestamps or broker sessions.

Events carry strategy, parameter hash, symbol, market, timeframe, signal bar,
availability time and deterministic identity. Re-evaluation yields the same ID;
this enables downstream persistent deduplication but does NOT implement a durable
consumer, position gating or restart-safe execution. A2 may qualify on successive
bars: position-aware entry suppression is still required downstream.

Events specify no fill price. Any later research execution must use the first
tradable price AFTER event availability with costs; never the signal close as a
convenient guaranteed fill. That next-price fill mechanism is NOT implemented
here. Exit events name the existing position side to exit, not an opposite order.

The sole accepted weekend-policy label is `research_hold_with_protective_stop`:
it identifies the intended research scenario only. No session calendar, enforced
stop, weekend gap fill, swap model or trade manager exists in these modules.
Strict 1% current-equity risk remains mandatory elsewhere; these modules do not
calculate lots or relax any account safeguards.

## Verification and remaining scope

36 local tests pass at this milestone: 13 existing state checks, 9 market-policy
checks, 14 mathematical/strategy checks. The last group uses explicitly synthetic
arithmetic vectors—not broker mocks, historical Forex data or performance evidence.
Checks cover EMA/ATR arithmetic, prefix causality, confirmed-swing availability,
channel exclusion, equality, variants, event identity, filter/exit independence,
warmup and invalid input. Package build includes the parameter JSON.

Trend/candlestick, impulse/retracement/candlestick and breakout/retest are explicitly
NOT IMPLEMENTED in the catalog and raise NotImplementedError. Contextual candles,
S/R, polarity, trendlines, higher-timeframe context joining, persistent signal
consumption and chronological Forex cost-aware execution remain subsequent work.
No confluence selection, OOS comparison or final holdout evaluation has occurred.
