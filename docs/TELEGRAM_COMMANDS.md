# Telegram interface

Only messages from the configured numeric owner ID **in that same user's private
chat** are accepted. Others receive no response. Channel posts/callbacks are not
handled. Arguments and configuration mutation are not supported.

| Command | Actual current behaviour |
|---|---|
| /start, /status | demo/read-only status, fresh account read if connected, risk configuration |
| /scan | one synchronous metadata discovery, recorded in audit; no orders |
| /positions | read bot magic + TEB: comment positions; unknown if disconnected |
| /performance | observed ALL-account deal monetary components, explicitly not strategy returns |
| /history | recent stored account deals, potentially stale; not completed bot trades |
| /reconcile | request a real read-only monitor observation; no execution authorization |
| /risk, /settings | validated limits; executable risk approval remains unavailable |
| /pause | persist pause; does not modify positions |
| /resume | always blocked pending research/reconciliation |
| /emergency | persistent emergency latch; pause, audit and reply; positions preserved |
| /closeall | disabled; no closing/confirmation workflow implemented yet |
| /help | command list |

Startup queues a read-only notice. State is bound to one owner and bot ID; a change
requires a separate state directory, preventing reassignment of queued private data.
/status also displays last-observation time and freshness (45-second threshold). Poll transport failures back off (max 60 seconds),
pause and log a redacted error. Queued pre-start messages are skipped. Consumption
is persisted before dispatch to prevent replay: a crash can lose an action, so a
reply is not a substitute for checking resulting broker state. There are no trade,
daily-summary or execution lifecycle notifications yet. The persistent outbox now
queues startup, observation failure/restoration, observed position/order changes and
owner replies. Delivery is at-least-once for queued messages, not guaranteed while
network/process is unavailable. No trading order can be retried by this mechanism.

## Owner connection sequence (for the later supervised session)

1. In the official Telegram app, open the verified `@BotFather` account.
2. Send `/newbot`, choose a display name and unique username ending in `bot`.
3. Keep the issued token private in the Windows process environment; never commit
   it, include it in a URL screenshot, paste it in an issue, or send it here.
4. Obtain your own numeric Telegram user ID through an approved private method,
   such as inspecting your own Bot API `getUpdates` response in a trusted local
   tool after messaging the new bot. Do not trust usernames or display names as IDs.
5. Configure `TELEGRAM_OWNER_ID` to that `message.from.id`; use a private chat.
6. Once a prepared environment is approved, start the read-only process and send
   `/start`, `/status`, `/pause`, `/emergency`. Verify another account gets silence.
7. If a token is exposed, revoke it via BotFather and replace the private environment.

This sequence does not certify connectivity; actual API testing is NOT VERIFIED.
