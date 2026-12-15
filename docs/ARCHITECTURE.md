# Architecture / ADRs

## Implemented flow

`cli -> Settings -> Store -> SafetyGate -> Controller -> MT5Broker (read only)`

Telegram's official HTTPS Bot API is accessed with Python's standard library.
MT5 is injected into the adapter, allowing software tests without an installed
terminal. Python's official MT5 package is an optional Windows dependency.
SQLite writes use transactions; WAL supports consistent online backups.

| Module | Responsibility | Boundary |
|---|---|---|
| config | immutable, range-checked process environment | no dotenv parsing; token excluded from repr |
| storage | audit, safety state, intent uniqueness, backups | no credentials; schema v1 |
| broker | identity, demo guard, reads and discovery | no order_send, no position mutation |
| market_data | closed-bar validation and gap detection | no gap interpolation |
| risk | pure demo sizing/preflight | caller-supplied state; no broker authorization |
| safety | persistent pause/emergency | submit always raises |
| telegram | private owner command routing and transport | no config mutation, no close commands |
| cli | lifecycle, process lock, polling and redacted logs | no automatic strategy scanning |

## Decisions

1. **Use this dedicated repository and the Arena-provided branch.** The repository
   was inspected with `gh repo view`; no unrelated implementation was touched.
   A second branch was not created: this session must use its assigned branch.
2. **Local Windows before VPS.** Windows terminal and Python must run on the same
   machine for actual MT5 integration. CI/Linux is used for mocked tests only.
3. **Fail closed before research.** No order submission exists until strategy,
   reconciliation and execution verification are built. A configuration switch
   cannot enable execution. All restarts pause; emergency state persists.
4. **Conservative classification.** Explicit cryptocurrency metadata is necessary
   but not sufficient. A fresh quote does not prove an open trading session.
   The portable MT5 Python interface does not supply a complete session calendar;
   all discovered candidates remain ineligible until a tested solution exists.
5. **Secrets only through private process environment.** An example file is a
   reference, not an automatic secret loader. Local account login is expected to
   be established privately in the terminal, with exact login/server binding.
6. **No synthetic profitability claims.** Test fixture account and price values
   exist only to verify invariants, not to supply market evidence.
7. **Serialized broker operations.** Single process and sequential polling avoid
   concurrent MT5 calls. Persistent intent IDs are only a primitive; they do not
   yet implement deal reconciliation or guarantee exactly-once execution.

## Planned, not implemented

A data export pipeline will produce checksummed raw broker datasets and manifests.
Independent candidate modules will feed an event-driven, cost-aware simulator.
Only a versioned, approved strategy could produce proposals; independent broker-
aware risk approval must precede an idempotent execution service. A ledger will
reconcile positions, pending orders and deals before entries are possible.

Future normalized schema migrations must add accounts, instruments, datasets,
strategy versions, signals, orders, positions, deals, risk events, daily equity,
permissions and health history. Current events/state are not a substitute for a
complete trading ledger. Unsupported database versions are rejected.
