# Demo operation readiness

**Not approved for automated demo trading yet.** Read-only integration is the next
external verification stage, after owner approval and a prepared Windows environment.
No live trading is supported.

Before any order-enabled version: verify demo account identity, crypto classification,
session and costs; export broker history; complete research and reject weak candidates;
implement ledger/reconciliation and safe order lifecycle; test rejected/partial/
ambiguous responses; verify restart ownership and netting safety; supervise minimal
size demo orders and verify broker deals. Resetting a database must never be a way
to evade daily-loss limits or duplicate order protection.

Current emergency procedure: stop new-entry attempts with `/emergency` (entries are
already disabled). Verify the reply/status. If necessary close positions **manually
in MT5**; this milestone provides no automatic close or position supervision. Stopping
Python does not close positions or remove broker-held stops. Inspect the terminal
when connectivity is uncertain. Do not rely on Telegram availability for safety.
