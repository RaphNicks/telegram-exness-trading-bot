# Local Windows first — supervised integration preparation

No VPS or cloud deployment is required. Trading is NOT enabled or approved. The
current user need not run another command yet: scripts are prepared for a coordinated
read-only verification session, not an unattended-trading installation.

## Target environment

Windows x64, 64-bit Python 3.11, official Exness MT5 terminal on the SAME machine,
privately authenticated dedicated DEMO account. Python/MT5 need a reliable network;
keep the computer awake during supervised checks. Windows operating-system support
and security patch status must be reviewed independently before unattended operation.
No MT4, browser-only terminal or phone-only terminal can supply this Python bridge.

The owner's existing Python 3.11/official MT5 installation and successful standalone
reads are useful but are not installation of the integrated package.

## Prepared repository wrappers

Use a reviewed checkout/archive of this development branch; do not merge or install
unreviewed code into unrelated projects. No administrator privileges are required by
the project scripts. Do not bypass organizational PowerShell security policy blindly.

1. `scripts/prepare-local.ps1` creates the repo-local Python 3.11 venv, installs pinned
   Windows extras and runs the offline database check. It does not start the bot.
2. Dot-source `scripts/configure-session.ps1` in the intended PowerShell session to
   set expected login/server/path privately. Add `-Telegram` only for a Telegram
   integration session: it prompts for numeric owner ID and a hidden token. Values
   are process-environment only, not written to disk or displayed by the script.
3. `scripts/verify-ledger.ps1` performs two REAL read-only observations in separate
   processes. It stops on a failed observation. This checks persistence across a
   normal restart, not disconnection/crash recovery or complete ledger correctness.
4. `scripts/start.ps1` explicitly clears a prior stop REQUEST and runs foreground
   long polling/monitoring. It does not clear pause/emergency or approve execution.
5. Stop with Ctrl+C in that window, or `scripts/stop.ps1` from another window using
   the SAME state directory. Wait for the process to exit; the marker is not proof
   it has exited. Blocking network/broker calls can delay shutdown.

These wrappers' actual runtime on the owner's computer is NOT VERIFIED. MT5 Algo
Trading can remain disabled for all current read-only operations. No Exness password
is accepted by these scripts: authenticate privately in the terminal. Expected login
and server are identity checks, not authentication credentials. No automatic dotenv
loading, persistent service/task or registry secret storage is installed.

## CLI interfaces

- `exness-bot check`: SQLite integrity/schema and offline lifecycle check.
- `exness-bot mt5-check`: actual Windows demo identity and discovery.
- `exness-bot reconcile-check`: one real read-only ledger observation.
- `exness-bot ledger-report`: LOCAL last observation, potentially stale.
- `exness-bot ledger-export`: PRIVATE CSV/JSON exports, no broker calls.
- `exness-bot backup`: SQLite online backup.
- `exness-bot run`: foreground read-only Telegram/monitor loop.
- `exness-simulate --describe-input`: schema only; real execution facts required to run.

Inspect actual connection evidence privately; do not post account login/server,
financial exports, environment dumps or tokens in public GitHub issues. No package
installation, wrapper success or previous screen implies trading readiness.
