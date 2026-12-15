# Existing-project audit and Forex-first migration plan

Audit baseline: `6e4310ba7535d2691b0fa1aa94215755b1cecf37`, same repository and
`arena/d55ab94b-telegram-exness-trading-bot` branch. Inspected source modules,
standalone scripts, PowerShell wrappers, tests, dependency/configuration files,
schema migrations, research outputs and documentation. No application rewrite.

## Existing architecture and completed source

Python >=3.11,<3.14; standard library core; optional official Windows MetaTrader5
5.0.5488 and numpy 2.4.6; setuptools build. SQLite schema 3. Windows foreground
process, no VPS/cloud dependency. Modules separate broker, config, ledger, state,
monitor, reporting, Telegram, pure risk and strict offline portfolio simulation.

| Area | Existing capability | Limitation/correction |
|---|---|---|
| MT5 | Demo/login/server/Exness guards, account/position/order/deal reads, bars/ticks, broker stop-risk calculation | Reuse; no submission, validation/confirmation/fill lifecycle or active trade management |
| Telegram | Official HTTPS long polling, numeric owner+private chat, outbox, pause/emergency, ledger status/history | Reuse; market/symbol/strategy controls absent, closeall/resume intentionally blocked |
| Database | Accounts, snapshots, positions, orders/history/deals, observation issues, checkpoints, daily first observation, reservations, outbox, instrument versions/quotes | Preserve all records; add market labels without reclassifying old crypto observations as Forex |
| Risk | 1% default, generic sizing, observed SL price risk and daily latch | Config allows non-1% values; supplied tick values/margin not enough for Forex; aggregate budget clipping can silently reduce intended trade risk |
| Data | Broker metadata/quotes, closed candle validation, actual export/checksum/audit | Discovery/recorder/export are crypto-only; no D1; no per-market config; grid checks assume UTC-aligned continuous intervals |
| Strategy | Six standalone exploratory crypto hypotheses | Not A1/A2 or the newly specified pullback/retest families; preserve as legacy crypto research only |
| Scanner | Read-only discovery and periodic forward observation | No production signal scanner, regime/indicator/candle/context engine or currency exposure |
| Simulator | Explicit source-linked linear-contract/cost/FX/margin facts, deterministic entries, basic risk and exports | Unverified numerical runtime, mandatory fixed target/holding cap, no trend exits, rejects weekend grids, no correlated currency risk/robustness metrics |
| Local operation | Python venv/session/start/stop/read-check wrappers; logs/backups | Preserve; new primary local target Windows 11 x64 (not a cloud service) |
| Tests | 13 actual SQLite/filesystem/subprocess checks | Retain; no current indicator/signal/Forex sizing/session/backtest/actual execution coverage |
| Docs/evidence | Extensive boundaries and owner-reported real crypto diagnostics | Keep history intact; do not imply those outputs validate Forex |

## Precise crypto assumptions and edit targets

- `broker.py:discover`, `data_engine.py:capture`, `scripts/collect_mt5_data.py`:
  crypto regex is the universe selector. Replace with shared conservative market
  classification and Forex-first ordering, not a hardcoded pair-name list.
- `config.py`, `.env.example`: no markets/timeframe/strategy settings; risk accepts
  up to 3%. Add Forex enabled/crypto disabled defaults, separate per-market settings,
  lock initial risk to 1%, explicit pending-review optional portfolio limits.
- `market_data.py`, `broker.py:bars`, collector/auditor/research tooling: no D1 and
  M5-led defaults. Research order D1/H4/H1/M15; retain old timeframes only as legacy.
- `migrations.py`, `data_engine.py`, reporting: add versioned market provenance,
  persist exclusion reasons and segregate legacy crypto reports from Forex.
- `telegram.py`, `cli.py`: expose primary market/strategy config and market-scoped
  discovery; never let an owner command bypass demo, risk or research gates.
- `risk.py`, new Forex valuation/exposure modules: use actual MT5 monetary/margin
  calculations; distinguish price units from pips; reject undersized risk budget
  and minimum-lot overflow rather than silently changing the mandatory 1% setting.
- `simulator.py` and research pipeline: session-aware discontinuities, no fixed small
  target forced on trend following, next-opportunity exits, chronology/purge/
  sensitivity, honest historical FX/spec/cost provenance. Do not claim Forex-ready
  performance before implementing/testing these corrections.
- README/architecture/status/research/installation docs: Forex-first Windows 11,
  experimental parameter register and explicit old-crypto evidence boundary.

## Risks and invariants

No approved strategy or execution path exists. Keep that gate; no live mode, no
martingale/grid/recovery sizing, no unprotected trades. Do not infer session status
from a fresh tick or Nigerian time. MT5 UTC epoch timestamps do not reveal historical
broker server offset/schedule by themselves. Weekend gaps are not automatically data
errors, but cannot be declared expected without schedule evidence either.

Metadata classification must require explicit Forex group evidence PLUS distinct
broker-reported currencies; currency_base/profit alone also describe metals/crypto.
Unknown/ambiguous symbols get an investigation reason. No suffix slicing, assumed
account currency or universal pip-value formula. Manual/external positions remain
unmanaged, but exposure cannot be ignored. Current specs are not historical specs.

Existing daily 3%, total risk 3%, counts 3/1 originate in the earlier user prompt;
preserve visibly as legacy values pending review, not silently assign new approvals.
New currency/consecutive-loss/drawdown caps remain UNAPPROVED/unset and therefore
cannot confer entry readiness. Initial risk is exactly 1% of current demo equity;
rounding down is allowed, minimum-lot risk overflow is not.

## Phased migration / internal implementation plan

1. Audit + scope correction commit (this document); preserve reusable source/data/history.
2. Shared Forex-first market policy, D1/H4/H1/M15 data path, labels/exclusion records,
   read-only Telegram market visibility; verify local state regression and unit rules.
3. Independent A1 EMA50/100, A2 close100/exit50, candle-pullback, retracement-candle,
   breakout-retest engines. Add causally confirmed structure, Wilder ATR14, SMA/EMA,
   candle context/confirmation and inspectable experimental settings. Begin with A1/A2;
   do not combine every indicator or pretend unfinished patterns are supported.
4. Real Exness Forex data/cost acquisition, chronological candidate comparisons,
   parameter-neighbour tests and simulator adaptations. Report NOT RUN if unavailable.
5. No strategy recommendation without evidence. Propose acceptance thresholds for
   review; don't invent universal pass levels or transfer crypto results.
6. Broker-validated 1% volume, currency exposure, approved caps, execution idempotency,
   broker result confirmation/partial fills/reconciliation under mandatory risk gate.
7. Confirmed bot-only closeall and tested stop/exit management plus remaining controls.
8. Supervised real demo/Telegram verification and forward operation; never live.
9. Update Windows 11 operating guide and verification matrix at each milestone.

Tests remain clearly separated: deterministic mathematical unit cases are not market
history or broker integration; actual broker/Telegram tests require the owner's real
environment. The latest specification permits mock execution/backtesting, but no
mock broker connection is needed for this first correction milestone.
