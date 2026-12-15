"""Pure demo preflight calculations, NOT an execution authorization token."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_FLOOR
import math


class RiskRejected(ValueError):
    pass


@dataclass(frozen=True)
class RiskInput:
    equity: float
    day_start_equity: float
    open_risk: float
    position_count: int
    symbol_positions: int
    bid: float
    ask: float
    quote_age: float
    entry: float
    stop: float
    side: str
    tick_size: float
    tick_value_loss: float
    volume_min: float
    volume_max: float
    volume_step: float
    minimum_stop_distance: float
    free_margin: float
    margin_per_lot: float
    commission_per_lot: float = 0
    slippage_distance: float = 0


def size_position(x: RiskInput, settings):
    for key, value in vars(x).items():
        if key != "side" and not math.isfinite(value):
            raise RiskRejected("Non-finite input")
    positive = (x.equity, x.day_start_equity, x.bid, x.ask, x.entry, x.stop,
                x.tick_size, x.tick_value_loss, x.volume_min, x.volume_max,
                x.volume_step, x.margin_per_lot)
    if min(positive) <= 0 or min(x.open_risk, x.position_count, x.symbol_positions,
            x.minimum_stop_distance, x.free_margin, x.commission_per_lot, x.slippage_distance) < 0:
        raise RiskRejected("Invalid account or symbol values")
    if x.side not in ("buy", "sell") or (x.side == "buy" and x.stop >= x.entry) or (x.side == "sell" and x.stop <= x.entry):
        raise RiskRejected("Invalid stop direction")
    if x.ask < x.bid or not 0 <= x.quote_age <= settings.max_quote_age:
        raise RiskRejected("Invalid or stale quote")
    if (x.ask - x.bid) / x.bid > settings.max_spread_fraction:
        raise RiskRejected("Spread exceeds limit")
    if x.equity <= x.day_start_equity * (1 - settings.daily_loss_limit):
        raise RiskRejected("Daily equity loss limit reached")
    if x.position_count >= settings.max_positions or x.symbol_positions >= settings.max_per_symbol:
        raise RiskRejected("Position limit reached")
    distance = abs(x.entry - x.stop)
    if distance < x.minimum_stop_distance:
        raise RiskRejected("Stop too close")
    unit_loss = (distance + x.slippage_distance) / x.tick_size * x.tick_value_loss + x.commission_per_lot
    budget = x.equity * settings.risk_per_trade
    if x.open_risk + budget > x.equity * settings.max_open_risk + 1e-9:
        raise RiskRejected("Insufficient aggregate budget for the required 1% trade; do not silently reduce risk")
    if budget <= 0:
        raise RiskRejected("Aggregate open risk limit reached")
    step = Decimal(str(x.volume_step))
    volume = float((Decimal(str(min(budget / unit_loss, x.volume_max))) / step).to_integral_value(rounding=ROUND_FLOOR) * step)
    if volume < x.volume_min or volume <= 0:
        raise RiskRejected("Calculated size below broker minimum")
    if volume * x.margin_per_lot > x.free_margin:
        raise RiskRejected("Insufficient free margin")
    return volume
