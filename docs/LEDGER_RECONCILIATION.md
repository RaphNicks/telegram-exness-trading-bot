# Read-only persistent broker ledger — schema 2

## Implemented scope

The application now stores account identity, account snapshots, positions, pending
orders, deal history, order history, reconciliation runs/issues, history checkpoints,
first-observed daily equity, an execution-intent reservation schema, and a durable
notification outbox. Schema 1 databases migrate transactionally to schema 2. Newer
schemas are rejected instead of overwritten. No broker password or Telegram token
is stored. Login/server and financial records are private local metadata.

`Reconciler` performs REAL MT5 reads only. No mocked adapter or simulator backs it.
The Linux workspace cannot execute those reads; actual integration is NOT VERIFIED.

## Observation protocol

1. Check exact configured DEMO account/login/server and Exness metadata.
2. Reject a state directory already bound to another account.
3. Read ALL positions and pending orders (not only magic-tagged positions).
4. Query deals/orders for the initial 30 days, or since the prior checkpoint minus
   one day. This is not an assertion of lifetime-complete history.
5. Request broker account-currency stop-price loss for each current position using
   fresh executable quotes and official `order_calc_profit` (not order_send).
6. Read positions/orders again and recheck identity. If execution-sensitive fields
   changed, reject the observation and retain prior committed current-state records.
   Price/profit marks are excluded from the comparison because they change normally.
7. Commit the observation, ticket-keyed history upserts, issues, checkpoint and
   paused status in ONE SQLite transaction. Query failure is never treated as empty.

Two matching reads are not an atomic broker transaction. A change may occur after
the final read. `observation_complete` means this read protocol succeeded, NOT full
reconciliation/ownership approval or readiness to execute. A checkpoint only advances
on a stable read. The one-day overlap cannot recover arbitrary older broker history
corrections; older initial/closed-history gaps require explicit review/backfill.

## Ownership and absent records

Magic+TEB: comment matches are `tagged_unverified`. One matching hint is an ownership
conflict; neither is external. No imported position is promoted to application-owned
without a proven application intent/deal chain. Netting accounts are flagged because
merged ownership is unsafe. External exposure is recorded but never modified.

An absent previously observed position becomes `absent_with_exit_evidence` or
`absent_unresolved`, never automatically a completed strategy trade. Both remain
review blockers. An absent pending order gets `absent_with_history` only when history
contains its ticket; this does not assert whether it filled or was cancelled.
Unresolved state persists. Reappearing tickets become current observations again.
There is no manual risk/ownership override or automated absence-resolution workflow.

Legacy/account-scoped unresolved intent reservations block readiness; there is no
submission/retry/resubmission code. Primary keys make repeated deal reads idempotent.
Deal tickets are not matched into round-trip strategy trades in this milestone.

## Risk observations, not approvals

Remaining stop-price risk is measured from the CURRENT executable quote to SL in
account currency and includes all account positions. Missing SL, invalid quotes,
unsupported sides and failed broker valuation make total risk unknown, not zero.
Future commission/swap/slippage and gap risk are not verified; this price risk is
not an execution approval. Pending-order exposure is flagged, not estimated away.

Daily equity is permanently recorded as FIRST OBSERVED that UTC day, not midnight.
A loss breach relative to that observation latches for that day even after recovery.
It survives restart. Actual midnight equity, deposits/withdrawal adjustment policy
and historical cashflow completeness remain unverified, so daily risk approval is
blocked. All successful observations still include STRATEGY_AND_EXECUTION_NOT_APPROVED.

## Lifecycle and commands

- `exness-bot reconcile-check`: real one-shot Windows read-only observation.
- `exness-bot ledger-report`: local last-observation summary; not fresh broker evidence.
- `exness-bot ledger-export`: PRIVATE CSV/JSON exports under state_dir/reports.
- `exness-bot check`: real SQLite integrity/schema check, no MT5/Telegram calls.
- `exness-bot run`: serialized broker observation/reconnect loop plus Telegram polling.

The monitor aims for 15-second read cycles, but network calls, broker reads and backoff
can delay them. Failure invalidates the current-session observation, pauses and retries
read-only connection with backoff up to 120 seconds. A restored observation never
resumes entries. All restarts invalidate freshness. Telegram considers an observation
stale after 45 seconds. `/reconcile` requests an immediate read-only cycle.

The durable outbox retries notices and owner replies with AT-LEAST-ONCE delivery;
a crash after send can duplicate a MESSAGE, never an order. State is bound to one
Telegram owner and bot ID so queued private replies cannot be reassigned to another
owner/bot. Tokens stay in process environment only. No webhook is removed automatically.

`/history` reports observed account deals, not completed bot trades. `/performance`
shows only observed account monetary deal components, including external trades
and cash adjustments; not strategy returns, win rate or verified account P&L.
`/positions` remains a fresh magic/comment-tagged read with unproven ownership.
Pause/emergency/closeall behavior remains read-only; no position management exists.

While the run loop is healthy, a SQLite online backup is taken once per UTC day into
state_dir/backups. This is not an off-host backup, retention scheduler or proof of
successful crash recovery. Backups/exports must have private Windows ACLs and disk
encryption. Offline maintenance commands also invalidate session freshness and pause.

## Verification

Twelve real SQLite/filesystem/subprocess checks passed on the Linux workspace.
They exercise schema migration, integrity, emergency persistence, no-unlock guard,
restart invalidation, concurrent-connection uniqueness, backup release, outbox
persistence and an actual CLI process. No broker/Telegram mocks, synthetic prices,
synthetic financial trades or fabricated integration evidence were used. Windows
migration, actual MT5 reconciliation, connection recovery and message delivery remain
NOT VERIFIED pending execution in the real integration environment.

## Schema 3: forward market observations

A subsequent transactional migration adds instrument_versions, instruments_current
and quote_observations. `exness-bot capture-market` first performs a real read-only
ledger observation, then records current metadata-classified crypto specifications
(including non-full-mode exclusions) and fresh quote observations where available.
The normal healthy run loop also attempts this every five minutes. No historical
coverage, bid/ask reconstruction or session-open proof is inferred.

Metadata fingerprints include trading specifications/valuation fields, not live
bid/ask/time or session volume counters. Version changes and removed/unclassified
symbols are audited. Tick values can change with conversion rates and produce new
versions; storage growth must be monitored. Old records are retained, not deleted.
These are time-stamped FORWARD snapshots, not verified specifications for older bars.
Quote failures are recorded as unknown, never invented prices. All instruments remain
execution-ineligible. Export includes the new tables; protect it as financial data.

The adapter also exposes official copy_ticks_range reads with timezone-aware bounds
and unknown-on-failure behavior. A bulk tick-export CLI/scheduler and per-tick data
quality validation are not implemented. Real market-recorder/tick retrieval is NOT
VERIFIED here. Current local suite has 13 actual state checks including schema 2->3.
