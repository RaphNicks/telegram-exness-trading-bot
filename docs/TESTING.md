# Testing

Executed in the connected Linux development environment on 2026-12-15:

- `python -m unittest discover -s tests -v`: **24 test methods passed**.
- `python -m exness_bot.cli check`: exit 0; SQLite schema/startup OK, demo/read-only,
  entries blocked; MT5 explicitly not verified.
- Editable package installation succeeded inside an isolated Python 3.11 venv.

Tests use synthetic objects and mocked MT5 calls. They cover sizing/costs/rounding,
rejection families, demo binding, symbol metadata, stale quotes, position ownership,
unknown broker state, incomplete candles, gaps, malformed bars, unauthorized users,
emergency persistence, paused restart, unique intent reservation and SQLite backup.
They verify no execution bypass and redacted Telegram transport errors.

No strategy/backtest/execution/reconciliation tests exist because those modules
are not implemented. Intent persistence is not execution reconciliation. No real
broker request, actual Telegram request, Windows startup or laptop check ran here.
The CI matrix is configured for Windows/Linux; consult GitHub checks for actual
runner results instead of assuming that a configured workflow has passed.
