# Official MT5 integration — read only

Pinned Windows dependencies: MetaTrader5 5.0.5488 and numpy 2.4.6. The official package
is imported only for actual Windows broker commands, not offline state checks.
Terminal and Python must run on the SAME Windows machine. No exchange substitute.

Every account-dependent read checks terminal connection, DEMO mode, configured exact
login/server and company metadata containing Exness. This is conservative account
binding, not cryptographic broker authentication. Read-only inspection is allowed
with trading/expert permissions disabled; those flags become execution blockers in
the ledger. Leave terminal Algo Trading disabled during all current checks.

Implemented adapter methods:

- connect/account/shutdown, fresh quote, metadata-based symbol discovery;
- all positions, magic/comment-tagged positions, pending orders;
- timezone-aware history deals/orders and OHLC bars;
- historical ticks through official copy_ticks_range (not bulk tick export);
- broker account-currency remaining stop-price loss through order_calc_profit.

None/query failure is an error, not an empty broker state. The monitor retries only
read operations with backoff, invalidating current observation on failure. See
[LEDGER_RECONCILIATION.md](LEDGER_RECONCILIATION.md) for captures/checkpoints/ownership.
Crypto discovery may select Market Watch symbols; that is not an order request.
Forward current specification snapshots are recorded with their observation times,
not used as historical facts for earlier bars.

No order_check/order_send, filling-mode negotiation, execution confirmation, stop
modification or closing exists. Session proof is unresolved. Snapshotting actual
positions/deals is not proof of a successful application trade or complete history.

## Actual verification status

The owner reported actual standalone demo connection, currency USD, 341 total symbols,
30 crypto metadata candidates and four full-mode crypto symbols. They subsequently
ran real data collection/audit/screening on their laptop and supplied textual reports.
The development environment has not independently accessed those raw files or terminal.

Integrated broker ledger, automatic disconnect/reconnect, forward recorder, tick
retrieval and broker stop-risk valuation remain NOT VERIFIED against actual MT5.
Official package installation/import in CI is distinct from terminal connectivity.

For a supervised session, authenticate privately in the official terminal, configure
expected demo login/server/path in the local process environment, and use the prepared
read-only verification wrapper. Do not send passwords, tokens or environment dumps to
chat/GitHub. See INSTALLATION.md. No new owner commands are required merely because
the implementation has been committed.
