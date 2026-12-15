# MT5 integration

Official dependency is pinned as the Windows-only optional extra in pyproject.toml.
It is not imported for offline startup/tests. No alternative exchange is used.

Adapter initialization attaches to a privately authenticated terminal. It checks
connection, exact expected login/server, DEMO trade mode, company containing Exness,
and account trade/expert permissions on each account-dependent read. This is a
conservative identity check, not cryptographic broker authentication.

Implemented: account, fresh bid/ask, symbol discovery, bot-tagged positions and
historical bars API. Missing positions return an error rather than an empty list.
Discovery attempts Market Watch selection for metadata-classified crypto symbols.
This can change Market Watch visibility but cannot place trades.

Not implemented: ticks export, pending orders/deals/history, full specification
snapshots, current session proof, order_check/order_send, filling-mode negotiation,
position modification/closing and startup reconciliation. No safe broker retry or
execution confirmation is claimed. Read failures are reported; a failed initial
connection exits safely. Runtime commands retry reads when requested; automatic
terminal reconnection is not implemented.

## Later supervised demo connection checklist

1. Obtain an Exness **MT5 demo** account in the owner's private Personal Area.
2. Install the official Exness MT5 terminal on the Windows development laptop.
3. Log into that demo account privately in MT5; never send the password to GitHub.
4. Record the exact numeric login, full server string and terminal executable path
   into the private process environment names documented in `.env.example`.
5. Confirm the terminal reports a connected demo account and the account permits
   expert trading. Do not enable trading for a live account.
6. Once the environment is prepared, use the connection-check entrypoint. Review
   account currency, discovery exclusions and terminal status without submitting orders.
7. Capture sanitized evidence; then acquire genuine historical data before research.

The current Linux development sandbox cannot execute the Windows terminal or
access the owner's laptop. All steps involving that terminal are NOT VERIFIED.
