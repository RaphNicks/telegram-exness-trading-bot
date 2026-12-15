# Verification report — 2026-12-15

> **Current status:** see [CURRENT_STATUS.md](CURRENT_STATUS.md). The original
> foundation matrix below is retained as chronological evidence, not a current
> feature list. Current source has schema 3 and 13 real local-state checks; the old
> mock-based suite was removed. No trading strategy or order execution is approved.


## Evidence

Dedicated GitHub repository confirmed using authenticated `gh repo view`:
`RaphNicks/telegram-exness-trading-bot`, default branch `main`. Initial commit
`e5fc018e9851623cb53226cca6a35bc1d76f5bfc`. Work uses assigned branch
`arena/d55ab94b-telegram-exness-trading-bot`; no other project was modified.

Python 3.11 editable installation succeeded in an isolated development venv.
25 unittest methods passed; offline CLI startup returned exit 0, schema 1,
demo-read-only and entries blocked. Actual MT5/Telegram access did not occur.
The pinned MT5 release was checked for existence in PyPI; installation/execution
of its Windows wheel was NOT VERIFIED.

## Acceptance matrix

| Requirement | Status | Evidence / missing work |
|---|---|---|
| Application startup | VERIFIED OFFLINE ONLY | CLI check initializes state/logging and exits 0 |
| Authorized Telegram responses | MOCK/SOFTWARE ONLY | handler tests; actual Bot API NOT VERIFIED |
| Unauthorized Telegram rejection | MOCK/SOFTWARE ONLY | sender/chat mismatch tests |
| Actual MT5 connectivity | NOT VERIFIED | Windows terminal/demo account unavailable |
| Dynamic crypto discovery | MOCK/SOFTWARE ONLY | metadata candidate discovery; none execution eligible |
| Market data retrieval | NOT VERIFIED | bars adapter exists; fixture validation tested |
| Reproducible strategy decisions | NOT IMPLEMENTED | research protocol only |
| Risk calculations | SOFTWARE TESTED | pure sizing tests, not integrated broker risk |
| Invalid orders rejected | EXECUTION BLOCKED | no submission path; broker rejection flow not implemented |
| Actual demo execution | NOT IMPLEMENTED / NOT VERIFIED | no order_send path |
| Position reconciliation after restart | NOT IMPLEMENTED | read filter/intent persistence are not reconciliation |
| Emergency stop | SOFTWARE TESTED | persistent latch and blocked submission; no broker mutation |
| Performance reports | NOT IMPLEMENTED | no actual trade ledger/backtests |
| Connection interruption recovery | PARTIAL | polling backoff; automatic MT5 recovery not implemented |
| Live remains disabled | IMPLEMENTED / SOFTWARE TESTED | live config and non-demo binding rejected; no orders |
| Windows process lifecycle | NOT VERIFIED | wrappers prepared, Linux smoke only |

## Phase status

1. Foundation implemented at initial scope; complete normalized trading schema pending.
2. Read-only MT5 groundwork implemented; actual integration, sessions/ticks/history pending.
3. Research protocol drafted; data, candidates and backtester pending.
4. Pure risk groundwork and blocked safety gate; execution/management/reconciliation pending.
5. Read-only Telegram surface implemented; actual API integration and notifications pending.
6. Offline foundation tests passed; full integration pending.
7. Demo readiness NOT ACHIEVED.
8. Production readiness NOT ACHIEVED; VPS work intentionally deferred.

## Genuine external blockers

- A Windows host running the official MT5 terminal with a privately authenticated,
  expected Exness demo account is necessary for actual broker evidence.
- Actual Exness historical data and cost/specification coverage are needed before
  research conclusions. No proxy data or fabricated backtests will be substituted.
- A privately configured bot token and explicit numeric owner ID are necessary for
  real Telegram testing. Do not post these credentials in issues or source files.

These blockers do not prevent further simulator, ledger and mocked-execution
engineering. They do prevent claiming verified broker connectivity, profitability,
demo readiness or completion. The project remains a first foundation milestone.

## CI follow-up

Initial milestone run `49545853463`: Linux job passed installation, all tests and
startup; Windows job failed at tests. Detailed logs could not be downloaded in
this sandbox (redirected log-storage hosts are inaccessible). Review identified
an unclosed SQLite backup connection, relevant to Windows file locking. Explicit
close and a regression test were added. This is a candidate fix, not proof of the
Windows failure's cause. Consult subsequent CI before claiming Windows success.
The local suite now contains 25 passing test methods.

## Real-data collector addition

Added scripts/collect_mt5_data.py and docs/DATA_COLLECTION.md following the owner's
request to use real data only. Syntax compilation and CLI help were executed;
Windows collection itself remains NOT VERIFIED. No mocked test was run for this
addition. User-supplied Windows outputs report a connected Exness demo account,
30 metadata-classified crypto symbols, four full-mode symbols, and recent valid
quotes/history after refresh. These are owner-reported standalone checks, not
agent-observed app integration, complete-history validation or execution evidence.

## Owner-reported collection and offline audit tool

The owner supplied collector coverage output requesting 2026-09-16T13:47:32Z to
2026-12-15T13:47:32Z. Four symbols each returned approximately 58 days, starting on
October 18, with roughly 32 leading days unreturned. Reported request errors,
conflicting duplicates and excluded invalid OHLC counts were zero; M5 reported
four internal missing slots per symbol. Raw CSVs have not been provided to this
environment, so their integrity and provenance have not been independently verified.

Added scripts/analyze_mt5_data.py to inspect those files locally without uploading
or connecting to MT5. Syntax compilation and --help succeeded here. Actual audit
results remain pending execution on the owner's files. No synthetic/mock test was
used. No backtest, profitability or execution readiness is claimed.

## Owner-reported CSV audit and exploratory screening implementation

Owner supplied the offline audit report: all 20 checksum comparisons true; zero
invalid/order/grid rows; no identical time+OHLC histories; about 58.25 days coverage,
with four internal M5 missing slots per symbol. Partial leading coverage remains.
This is owner-reported evidence, not direct access to raw broker files.

Added scripts/screen_mt5_strategies.py with six fixed exploratory hypotheses,
next-bar side-aware modeled fills, stop-first ambiguity, explicit scenario costs,
train/validation metrics, reserved final test interval and trade/period exports.
This is NOT the required complete broker-specification-aware simulator. It reports
normalized price-risk R, not account-currency returns, and cannot approve trading.
Syntax compilation and --help succeeded; execution on actual CSVs and numerical
behaviour are NOT VERIFIED here. No mocks/synthetic fixtures were used or run for
this addition. See docs/EXPLORATORY_SCREENING.md for the limitations.

## First owner-reported strategy screen

Owner provided the summary for screening-20261215T140457597074Z. All six pooled
validation mean R values are negative under the explicit hypothetical cost scenario.
Recorded rounded values/trade counts in research/results/2026-12-15-owner-screening.json
and research/STRATEGY_RESEARCH.md. No candidate advances; final 20% remains unscored.
This proves neither a universal absence of edge nor actual broker profitability;
raw trades have not been independently recomputed here.

Added scripts/diagnose_mt5_screen.py for offline attribution of the EXISTING trades,
without strategy changes or test-interval evaluation. Syntax/help passed. No mocks,
synthetic data, broker execution or new numerical validation was performed here.

## Owner-reported diagnostic review — no candidate promoted

The owner ran the unchanged-trade diagnostic locally and supplied its tables.
All six pooled after-spread/slippage, before-commission/carry mean R values are
negative, and every candidate/instrument aggregate is negative. H1 mean reversion
is the only positive timeframe aggregate shown (+0.1462R, 39 trades); this does not
survive any claimed statistical/independent confirmation because none was performed.
Full supplied tables and decision boundaries are recorded in
research/results/2026-12-15-owner-diagnostics.md. No raw trade files were independently
read here; no numerical verification, significance or actual broker fill agreement
is claimed. This research round closes without candidate promotion, strategy tuning,
cost changes or reserved-test evaluation. No additional test/mock execution occurred
in this documentation update. Trading remains disabled and application integration
requirements remain outstanding.


## Persistent read-only backend milestone

Delivered schema 2->3 migrations, account-bound broker ledger and stable double-read
observation, history upserts/checkpoints, explicit ownership/absence blockers,
first-observed daily equity and latches, stop-risk valuation, read-only reconnect
monitor, durable outbox, private ledger exports, forward instrument/quote records,
strict explicit-facts offline portfolio simulation interface and local Windows
lifecycle wrappers. All submission/close/modify paths remain absent or blocked.

The old mock-based suite was REMOVED at the owner's request. Thirteen REAL local
SQLite/filesystem/subprocess checks pass; no fake broker responses or synthetic
market/trade fixtures were used. Offline CLI reports schema 3 and integrity OK.
Source compilation, simulator help/schema and required-bundle refusal pass. No
financial simulator output or actual broker order was produced in this environment.

GitHub run 49564222127 for code commit 26860e3 passed Linux+Windows jobs. Windows
also successfully installed/imported the official pinned MT5 wheel and parsed
PowerShell scripts, WITHOUT connecting a terminal or running those wrappers:
https://github.com/RaphNicks/telegram-exness-trading-bot/actions/runs/49564222127

This does not verify actual broker ledger state, disconnect recovery, Telegram,
numerical historical simulation, demo execution or unattended deployment. Detailed
current acceptance boundaries: CURRENT_STATUS.md, LEDGER_RECONCILIATION.md and
PORTFOLIO_SIMULATOR.md. No owner action is needed until the supervised actual
integration attempt is agreed; no credentials should be sent through chat/GitHub.
