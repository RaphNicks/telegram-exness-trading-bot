# Phase 2: Forex-first data correction

Same application, same MT5 adapter and ledger. Forex enabled by default; crypto
disabled and secondary. Configuration is separate per market: enabled, strategy,
timeframes, exact-symbol selection/exclusions and spread ceiling. Defaults for Forex
research are D1/H4/H1/M15; legacy intraday frame reads remain available, not primary.

Shared `markets.py` requires explicit Forex/FX/currency-group metadata AND distinct
supported fiat base/profit codes. Supported currency codes are classification metadata,
not a hardcoded list of pairs, account currency or contract assumptions. Unknown
codes/groups and conflicting Forex/crypto descriptions are investigatory. Names and
suffixes alone never classify an instrument. Forex sorts before optional crypto.
No instrument becomes execution-eligible: schedules/approval remain unverified.

`broker.discover`, `MarketRecorder` and the collector use the same classification
and policy. Disabled crypto does not select symbols or request its quotes/history.
Its metadata can remain visible for audit. All discovered/excluded symbols get a
reason. Schema 4 adds market provenance and discovery decisions. Old observations
retain `legacy_unknown`, never silently Forex. Account ledger continues to observe
ALL exposure, including manual/disabled-market positions, without managing it.

The historical collector moved into the package (`exness-collect`); the old script
path is a compatibility wrapper for a reviewed checkout/installed package, not a
single self-contained download anymore. New defaults: --market forex, --days 365,
--timeframes D1. H4/H1/M15 are explicit options; defaulting to D1 first respects the
research order and limits laptop work. The requested period is not a coverage claim.
Crypto needs its own explicit enabled configuration and --market crypto request.
Exports are in separate `data/exness-demo-<timestamp>/<market>/` directories, with
market on manifests/datasets and hashes unchanged in meaning. No price interpolation.

Daily bars may follow broker/server/DST boundaries rather than UTC midnight. Export
excludes the latest D1 bar at the FIXED extraction cutoff; it does not use a later
wall-clock boundary as proof of historical completeness. The validator conservatively
confirms D1 using the next observed bar opening unless schedule evidence is available.
Daily nominal duration/span and grid-slot counts are not actual market-open coverage.
Daily close-age is left unknown without schedule facts. Epoch times are UTC; neither
server timezone nor sessions are inferred from the owner's local timezone.

The auditor accepts D1 and broker-offset Forex anchors (minute resolution), reports
interval discontinuities without declaring weekends corrupt or automatically expected,
and marks session schedule unverified. It defaults to the latest Forex export; legacy
crypto is explicit --folder only. The legacy six-candidate crypto screener refuses
Forex manifests. Strict simulation bundles require matching explicit market labels
on every source; they still lack Forex weekend/trend-exit support and are NOT approved
for Forex results. No existing crypto result is recycled as Forex evidence.

Initial risk setting is exactly .01, enforced by configuration. The legacy sizing and
simulator reject insufficient aggregate budget for a full intended 1% trade instead
of silently reducing risk to remaining allowance. This is not broker-validated Forex
lot sizing: that remains phase 6 and actual account-currency calculations are required.
Legacy portfolio/spread caps remain visible pending review, not new Forex approvals.

Verification: original 13 local-state checks preserved. Additional deterministic
metadata/configuration/schema/DST-clock cases are software unit checks only, not
invented historical results or mocked MT5 responses. Actual Forex symbol discovery,
quotes/history, server schedules and execution remain NOT VERIFIED in the owner's
terminal. Windows 11 x64 is now the local target; no VPS/cloud dependency was added.
