# Verification policy: no broker mocks or synthetic market fixtures

The owner requested no mocked verification. The old mock/synthetic software suite
has been removed from the working source tree. Historical 25-test reports describe
an earlier milestone and must not be cited as current integration evidence.

## Current executed local checks

`python -m unittest discover -s tests -v`: **13 actual local-state checks passed**.
These use SQLite databases, filesystem operations and an actual subprocess; no
mocked MT5/Telegram API, invented prices or synthetic trade records are supplied.
They verify schema/integrity/migration (including schema 2->3), restart pause and invalidation, emergency
persistence, blocked submit, reservation uniqueness across actual connections,
backup handle release/readability, outbox persistence, unknown-versus-zero state,
nonfinite state rejection and actual offline CLI startup/lock cleanup.

`python -m exness_bot.cli check`: schema 3, actual SQLite integrity OK, entries blocked.
`python -m compileall -q src scripts`: succeeded. Offline simulator --help and
--describe-input succeeded; absent required --bundle refused with exit 2. This is
interface validation, NOT numerical simulation verification.

## Confirmed hosted CI milestone

GitHub Actions run 49562236879 for commit 8a771dc passed BOTH Linux and Windows jobs:
https://github.com/RaphNicks/telegram-exness-trading-bot/actions/runs/49562236879

Those jobs installed the core package, ran the 12 real local-state checks and offline
startup. They did not connect MT5 or Telegram. Later changes require their own CI
result. CI now also compiles source, displays simulator schema, installs/imports the
pinned official Windows MT5 wheel and parses PowerShell wrappers without running them.
Configured steps are not automatically proof of successful execution; check each run.

## Explicitly NOT VERIFIED

Actual application broker snapshots, reconciliation of real positions/orders/deals,
mid-read changes, account switch/disconnect recovery, ownership resolution, Telegram
transport/authorization against the real API, outbox delivery, Windows wrapper runtime,
strict portfolio simulation on actual enriched inputs, cost/FX/margin provenance,
order execution, close-all and supervised demo forward trading. No fake integration
objects are substituted to mark these complete. The earlier standalone real-terminal
outputs are owner-reported evidence and do not verify the new integrated application.


Latest confirmed schema-3 hosted run at documentation time: 49564222127, commit
26860e3, both jobs successful, including Windows official package installation/import
and actual PowerShell parser checks. Thirteen local-state checks were present. The
terminal, broker network and Telegram were not invoked in this CI run.
https://github.com/RaphNicks/telegram-exness-trading-bot/actions/runs/49564222127
