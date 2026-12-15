# Architecture and decisions

## Runtime flow (read-only)

`CLI -> Settings -> Store/migrations -> BrokerMonitor -> Reconciler -> official MT5`

`CLI -> official Telegram long polling -> owner Controller -> read-only broker/ledger`

`healthy broker observation -> periodic MarketRecorder -> forward metadata/quote ledger`

`SafetyGate` blocks every submission independently. There is no order_send route.

## Components

| Module | Implemented responsibility | Important boundary |
|---|---|---|
| config | immutable environment config and validated demo limits | secrets never in dotenv loader/log output |
| migrations/storage | schema 1->2->3, transactional audit/state, backups, outbox | local private financial metadata; no secrets |
| broker | expected demo identity, account, all/tagged positions, pending orders, history, bars/ticks, stop-risk valuation | official package only; no execution/mutation |
| ledger | stable double-read protocol, history upserts/checkpoints, ownership/absence issues, daily observations | matching reads are not atomic broker reconciliation or execution approval |
| monitor | serialized safe read-only reconnect/backoff and notifications | observes positions; does not manage their stops/exits |
| data_engine | current forward specifications/universe/quote observations | not historical execution facts or session proof |
| market_data | completed-candle validation and gap detection | no price interpolation |
| risk | legacy pure preflight sizing building block | caller supplied state, no independent execution authorization |
| safety | pause/emergency and unconditional submit refusal | no unlock/config bypass |
| telegram | numeric private owner authorization, status/ledger controls | no closing, trading or mutable settings |
| reporting | private observed ledger/deal exports | deal cash components are not round-trip strategy performance |
| simulator/simulation_cli | strict offline linear-contract portfolio model with explicit facts | numerical execution NOT VERIFIED; not production backtester acceptance |
| scripts/collect*, analyze*, screen*, diagnose* | standalone real-data research tools | scenarios/owner-reported results distinct from broker execution |

## Storage and safety

Schema 3 adds forward instrument version and quote observations to schema 2's accounts,
snapshots, positions, pending/history orders, deals, runs/issues, checkpoints, daily
observations, intent reservations and outbox. Account+ticket keys deduplicate history.
Schema migrations use transactions; unsupported newer databases are not downgraded.
Credentials are never database fields. Logs rotate; online backups include WAL state.

State directories bind to one expected demo login/server and one Telegram owner/bot.
A local exclusive-create process lock prevents accidental duplicate local instances;
it is not distributed or robust auto-recovery locking. Start always pauses and marks
prior session observations invalid. Stale/failed reads cannot become a zero position
count or zero risk approval. Emergency persists; no execution-unlock command exists.

## Architectural decisions

1. Dedicated existing repository and Arena-assigned branch, not another implementation.
2. Local Windows first; no VPS, web dashboard, frontend host or cloud dependency.
3. Official MT5/Telegram integrations only. No mocked broker path or fabricated prices.
4. Old mock-based tests removed at owner's request. Real SQLite/filesystem/subprocess
   checks remain, with actual broker integration explicitly unverified until performed.
5. Conservative crypto metadata classification; names alone are not evidence.
6. A fresh quote is not session-open proof; discovered symbols remain entry-ineligible.
7. All broker calls serialized. Retries are safe reads only; no blind order resubmission.
8. Magic/comment hints never prove ownership, especially on netting accounts.
9. Research can conclude no edge. Negative initial findings do not justify tuning the
   same validation set until it looks profitable. Final test stays reserved.
10. Current forward specifications are not historical facts. Simulator inputs must
    document conversions, margin/costs and model limitations explicitly.

## Remaining engineering

No approved strategy, submission/confirmation lifecycle, partial fills, close-all,
stop modification, executable risk authorization, full historical fact-enrichment,
round-trip performance ledger, tick exporter, signed/scheduled Windows service,
VPS deployment or complete integration/recovery certification is claimed. Simulator
currently needs synchronized symbols on one timeframe per run. A protocol-level
read-only observation is not the same thing as safe order reconciliation.
