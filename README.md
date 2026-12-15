# Independent Telegram / Exness MT5 bot

**Status: persistent read-only backend plus research tooling; not a completed trading system. DEMO ONLY, READ ONLY.**

Local Windows first; no VPS, hosted frontend or cloud service is required for development.
Repository: https://github.com/RaphNicks/telegram-exness-trading-bot

[Current milestone, verified checks and remaining blockers](docs/CURRENT_STATUS.md)

## Implemented

- Python 3.11–3.13 package with validated environment configuration; no runtime dependencies in offline mode.
- SQLite schema v3: migrations, account/position/order/deal ledger, observation issues,
  forward instrument versions/quotes, daily observations, durable outbox and backups.
- Rotating local logs, graceful polling shutdown, single-process state-directory lock.
- Official MT5 package adapter: expected demo account binding, Exness identity check,
  account/position reads, metadata discovery, quote validation, historical bars API.
- Conservative instrument classification: broker path/description, not guessed symbol names.
  All discovery results currently remain ineligible pending session verification.
- Closed-candle validation and gap reporting for M5/M15/M30/H1/H4.
- Pure risk preflight calculations with cost allowance, volume-step rounding, margin,
  spread, stale quotes, position count, daily equity loss and aggregate risk checks.
- Official Telegram Bot API long polling; private-chat numeric owner authorization;
  read-only commands, persistent pause/emergency controls. No execution path.
- 13 real SQLite/filesystem/subprocess checks; no broker mocks or synthetic market fixtures.
  Historical mock-based suite removed at the owner’s request.
- Read-only account-bound reconciliation and connection-monitor/retry loop; uncertain
  ownership/absences and incomplete daily risk stay blocked.
- Windows setup/private session/start/stop/verification wrappers; CI for Linux/Windows.
- Strict offline linear-contract portfolio simulator with explicit cost/FX/margin
  inputs and source checksums. Numerical execution on enriched real data NOT VERIFIED.
- Standalone actual-demo data collector, offline integrity auditor, six fixed
  exploratory strategy screens and unchanged-trade diagnostics.
- Owner-reported research: all six pooled validation outcomes negative under the
  stated scenario costs. No candidate approved; final test interval remains reserved.

## Not implemented / not verified

No selected strategy, complete VERIFIED broker-aware simulator, automatic trade
signal scans, order submission, position modification, confirmed close-all, completed
strategy-trade matching or verified strategy performance pipeline. Actual historical CSVs reside on
the owner’s laptop; they are not committed or independently accessible here. The risk function is a tested building block, not a
complete executable risk service. The new ledger observes risk but cannot approve
entries with unverified daily baseline/costs/ownership. The owner reports successful standalone actual
MT5 reads/collection; backend broker integration and Telegram network integration
remain unverified. Existing positions are **not** actively managed by this milestone.

`/resume` always refuses. `/closeall` explicitly reports unavailable. Live-account
connections and live-mode configuration are rejected. Exploratory historical-bar
scenario outcomes are recorded, but no verified profitability, broker execution or
complete account backtest is claimed.

## Navigation

- [Architecture and decisions](docs/ARCHITECTURE.md)
- [Persistent read-only ledger and recovery](docs/LEDGER_RECONCILIATION.md)
- [Strict portfolio simulator and required facts](docs/PORTFOLIO_SIMULATOR.md)
- [Verification and blockers](docs/VERIFICATION_REPORT.md)
- [Research protocol and status](research/STRATEGY_RESEARCH.md)
- [First research round: negative results and limitations](research/results/2026-12-15-owner-diagnostics.md)
- [Telegram commands](docs/TELEGRAM_COMMANDS.md)
- [Local Windows readiness](docs/INSTALLATION.md)
- [Testing](docs/TESTING.md)
- [Security](docs/SECURITY.md)

Developer verification (inside the configured development environment):
`python -m unittest discover -s tests -v` and `python -m exness_bot.cli check`.

Owner installation/deployment is deliberately deferred until the application is
ready for supervised integration. Do not connect a live account or rely on this
milestone to manage capital. See the verification report for phase-by-phase scope.
