# Risk management status

Demo defaults: 1% equity per trade, 3% day-start-equity loss cap, 3% aggregate risk,
3 total positions, 1 per instrument. These settings are not live-trading defaults.
Environment changes require restart; values over 3% or position caps over 3 are
rejected. There is no chat-based configuration mutation.

`size_position` calculates stop-distance loss using tick size and loss tick value
in account currency, plus supplied per-lot commission and slippage allowance. It
rounds down to a decimal volume grid, enforces min/max, stop direction/distance,
spread fraction, quote age, count, remaining aggregate risk and free margin. Tests
include a fixture specifically for each rejection family.

**Not production approval:** the caller currently supplies equity, daily baseline,
open risk and margin/lot. No integrated service obtains or reconciles them. Future
implementation must use actual broker account-currency loss/margin calculations,
check price grid and freeze/stops levels, derive conservative risk for all existing
positions (missing stop means reject), treat external exposure and account mode
explicitly, and persist account-scoped UTC daily equity including deposit policy.
Daily-loss lockout must latch for the day rather than disappear after equity recovery.
Gaps can exceed stop-based risk; stops do not guarantee the configured loss cap.

Emergency and restart block entries independently of risk calculations. No strategy
can use the current package to send orders: the only submit interface always raises.
