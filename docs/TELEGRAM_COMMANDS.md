# Telegram interface

Only messages from the configured numeric owner ID **in that same user's private
chat** are accepted. Others receive no response. Channel posts/callbacks are not
handled. Arguments and configuration mutation are not supported.

| Command | Actual current behaviour |
|---|---|
| /start, /status | demo/read-only status, fresh account read if connected, risk configuration |
| /scan | one synchronous metadata discovery, recorded in audit; no orders |
| /positions | read bot magic + TEB: comment positions; unknown if disconnected |
| /performance, /history | explicitly unavailable; no fabricated zero returns |
| /risk, /settings | validated configured limits; exposure is NOT reconciled |
| /pause | persist pause; does not modify positions |
| /resume | always blocked pending research/reconciliation |
| /emergency | persistent emergency latch; pause, audit and reply; positions preserved |
| /closeall | disabled; no closing/confirmation workflow implemented yet |
| /help | command list |

Startup sends a read-only notice. Poll transport failures back off (max 60 seconds),
pause and log a redacted error. Queued pre-start messages are skipped. Consumption
is persisted before dispatch to prevent replay: a crash can lose an action, so a
reply is not a substitute for checking resulting broker state. There are no trade,
daily-summary, disconnect/reconnect or execution lifecycle notifications yet.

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
