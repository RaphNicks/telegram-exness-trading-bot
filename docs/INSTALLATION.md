# Local Windows development readiness

Owner installation is **not requested yet**: this milestone is not ready to trade.
Development and software testing happen in the connected GitHub environment.
No VPS dependency has been introduced. Full owner deployment commands will be
supplied after research, execution and reconciliation are implemented and reviewed.

For a later supervised integration session, the target is a supported 64-bit
Windows computer, 64-bit Python 3.11 (matching the official MT5 wheel), an installed
Exness MT5 terminal, a dedicated Exness demo account, a private Telegram bot, and
reliable internet. Verify current package compatibility before setup.

Prepared interfaces, not a deployment claim:

- `exness-bot check`: offline startup/schema smoke check; no broker/network access.
- `exness-bot mt5-check`: demo identity, account and discovery check on Windows.
- `exness-bot run`: foreground read-only polling; Ctrl+C requests graceful stop.
- `exness-bot backup`: SQLite online backup in the protected state directory.
- `scripts/start.ps1` and `scripts/check-mt5.ps1`: wrappers expecting a prepared venv.

Configuration is process-environment based; `.env.example` documents names and
placeholders. Merely creating `.env` does not load it. Do not put real credentials
in Git or send them to this conversation. Runtime needs no Exness password: the
terminal must already be privately authenticated. Expected login and server are
mandatory identity checks, not credentials.
