# Troubleshooting

- **Offline startup works but MT5 does not:** offline tests do not load MT5. Actual
  checks require Windows, compatible installed package and the official terminal.
- **Application stopped:** inspect local environment names, demo login/server and
  terminal connectivity. Logs intentionally redact exception details to avoid secrets.
- **Locked state directory:** another process may be running. Verify it is stopped
  before removing a stale `var/process.lock`. Never run competing pollers.
- **Telegram silence:** check numeric owner ID and private-chat ID, bot token,
  network access and whether another poller/webhook is consuming updates. No webhook
  removal is performed automatically. Unauthorized users intentionally get silence.
- **Crypto symbol excluded:** inspect broker description/path and specifications.
  Names such as BTCUSD are not sufficient. Fresh quotes do not verify session status.
- **Resume blocked:** expected; no approved strategy exists. Editing pause state or
  risk environment settings cannot enable submission.
- **Positions unknown:** a failed broker query is not proof of zero positions. Check MT5.
- **Close-all unavailable:** expected in the read-only milestone. Use terminal controls
  if closure is necessary. Never test closure on a live account.
- **`.env` ignored:** expected; the application reads the process environment only.
- **After restart:** entries are always blocked; no reconciliation success is claimed.


## Read-only ledger/monitor additions

- **Account/state binding mismatch:** use a distinct state directory for each demo
  account and Telegram owner/bot. Do not delete financial state to bypass controls.
- **MIDNIGHT_EQUITY_NOT_VERIFIED:** expected; first observation is not actual midnight
  equity. It is a readiness blocker, not an instruction to edit the database.
- **Tagged or absent position issues:** tags are not proof of ownership, and a missing
  position is not automatically a completed bot trade. Manual review is needed.
- **Old `/history` data:** history is a local observed account ledger, not guaranteed
  complete lifetime history or a fresh broker query. Check last observation time.
- **Stop marker present:** the explicit start wrapper clears only the graceful stop
  request. It never clears emergency state or approves entries.
- **Simulator refuses facts/bars:** do not insert zero fees, flat bars or today's
  specifications to silence validation errors. Review PORTFOLIO_SIMULATOR.md and
  obtain real facts or explicitly label an assumptions-based scenario.
