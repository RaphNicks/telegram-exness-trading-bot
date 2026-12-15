# Current milestone: persistent read-only operation and explicit-facts simulation

**Not a completed or trade-ready system. DEMO only; execution stays disabled.**

## Delivered in this milestone

1. SQLite schema 3, with transactional migration from earlier versions. Accounts,
   snapshots, current positions/orders, history deals/orders, runs/issues/checkpoints,
   daily equity observations/latches, reservations and durable notification outbox.
2. Read-only broker capture/reconciliation protocol, including all external exposure,
   stable double-read comparison, account binding, unresolved disappearance tracking
   and conservative ownership. Successful observation never authorizes execution.
3. Serialized connection-monitor/backoff loop, observation freshness, queued startup/
   health/state-change notifications and owner replies. All restarts remain paused.
4. Forward instrument/universe versioning and actual fresh-quote observations, tagged
   as current snapshots rather than historical execution facts. Historical tick-read
   adapter is present; bulk tick export remains unimplemented.
5. Actual account-currency stop-price risk observations through broker calculations.
   Missing quote/SL/valuation means unknown risk. Daily first observation is explicitly
   not a verified midnight baseline, so executable risk approval remains unavailable.
6. Owner-only `/reconcile`, ledger-aware status/history and account deal-component
   reporting. Account cash adjustments and external trades are not strategy returns.
7. Offline linear-contract portfolio engine with next-bar proposals, tick/volume/stop
   constraints, cash/margin/equity/risk checks, modeled commissions/carry/slippage,
   conservative exits and trade/equity/daily/monthly exports. All execution/FX/cost
   inputs must be explicit and raw market rows must match referenced CSVs. This engine
   is NOT numerically verified on real enriched input and is not a full production
   backtester. Mixed timeframes require separate runs.
8. Windows environment preparation, private session configuration, foreground start,
   graceful stop request and two-process read-only verification wrappers. No VPS.
9. Mock-based suite removed. Real local-state verification only; no synthetic market
   data or invented broker responses used for this milestone.

## Executed verification

- 13 actual SQLite/filesystem/subprocess checks pass in the Linux workspace.
- Actual offline CLI startup: schema 3, integrity OK, entries blocked.
- Source compilation and simulator help/schema succeed. Missing bundle is refused.
- GitHub CI run 49564222127 (code commit 26860e3): BOTH Windows and Linux jobs passed.
  Windows also installed/imported the pinned official MT5 package and parsed all
  PowerShell wrappers without executing them. No real terminal/API was contacted.
  https://github.com/RaphNicks/telegram-exness-trading-bot/actions/runs/49564222127
- The later currency-change guard is source-reviewed/compiled and included in local
  checks but has no real account-switch integration evidence. Consult current CI for
  the latest commit rather than treating a past run as evidence for all future code.

## Research unchanged

The owner reported about 58 days of actual exported crypto bars. All six initial
pooled validation outcomes were negative under explicit hypothetical costs. Full
results/limitations are in research/STRATEGY_RESEARCH.md. No candidate is promoted,
no tuning performed and the final test interval remains reserved.

## Not verified / missing

- Actual integrated ledger observations/restart reconciliation and disconnect recovery
  on the owner's Windows terminal. Standalone owner-reported checks are distinct.
- Actual Telegram transport, owner/unauthorized-user checks and outbox delivery.
- Forward recorder, ticks and broker stop-risk calculations against real MT5.
- Historical costs/FX/margin/specification evidence and strict simulation numerical
  traces. A bundle builder from verified facts is not implemented. The current price
  CSVs alone cannot provide missing historical facts honestly.
- Strategy acceptance, live signal scanning, executable risk authorization, order
  checks/submission/confirmation, partial fills, position management and close-all.
- Matched completed strategy trades, production performance reports, independent
  security review, ordinary disconnection/crash exercises and VPS/service deployment.

## Next external verification boundary

The implementation is ready for a reviewed READ-ONLY integration attempt, not
certified integration or demo execution. The prepared Windows wrapper can observe
the actual demo account twice in separate processes. Coordinate that later; no owner
command, token disclosure, deposit or Algo Trading enablement is required now.
Do not claim the full project complete or use these modules to manage capital.
