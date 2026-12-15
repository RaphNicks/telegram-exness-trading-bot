"""Research decisions only. No strategy imports a broker or execution interface."""
from dataclasses import dataclass, asdict
import hashlib
import json

from ..markets import FOREX_TIMEFRAMES
from ..technical import completed


@dataclass(frozen=True)
class Context:
    symbol: str
    timeframe: str
    market: str = 'forex'

    def __post_init__(self):
        if self.market != 'forex' or self.timeframe not in FOREX_TIMEFRAMES or not self.symbol:
            raise ValueError('This registered strategy family is Forex research only')


@dataclass(frozen=True)
class Event:
    id: str
    strategy: str
    parameter_hash: str
    market: str
    symbol: str
    timeframe: str
    kind: str  # entry or exit intent; not an accepted/executed order.
    side: str  # Side to enter, or side of existing position to exit.
    signal_bar_open: int
    available_at: int
    reason: str
    stop_distance: float | None = None


@dataclass(frozen=True)
class Decision:
    events: tuple[Event, ...]
    reason: str
    measurements: dict


def prepare(candles, as_of):
    return completed(candles, as_of)


def event(strategy, parameters, context, bar, kind, side, reason, stop_distance=None):
    digest = hashlib.sha256(json.dumps(asdict(parameters), sort_keys=True, allow_nan=False).encode()).hexdigest()
    key = [strategy, 'v1', digest, context.market, context.symbol, context.timeframe,
           bar.open_time, bar.close_time, kind, side, reason]
    identifier = hashlib.sha256(json.dumps(key, separators=(',', ':')).encode()).hexdigest()
    return Event(identifier, strategy, digest, context.market, context.symbol, context.timeframe,
                 kind, side, bar.open_time, bar.close_time, reason, stop_distance)
