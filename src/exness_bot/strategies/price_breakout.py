"""A2: prior-bar breakout and channel exit research, separate from A1."""
from dataclasses import dataclass
import math

from ..technical import atr, period_check
from .common import Decision, event, prepare


@dataclass(frozen=True)
class Parameters:
    entry_lookback: int = 100
    exit_lookback: int = 50
    entry_reference: str = 'close'
    exit_reference: str = 'close'
    atr_period: int = 14
    atr_multiple: float = 2.0
    weekend_policy: str = 'research_hold_with_protective_stop'

    def __post_init__(self):
        for value in (self.entry_lookback, self.exit_lookback, self.atr_period):
            period_check(value)
        if not math.isfinite(self.atr_multiple) or self.atr_multiple <= 0:
            raise ValueError('ATR multiple must be positive and finite')
        if self.entry_reference not in ('close', 'high_low') or self.exit_reference not in ('close', 'high_low'):
            raise ValueError('Unknown channel reference variant')
        if self.weekend_policy != 'research_hold_with_protective_stop':
            raise ValueError('Only documented research weekend holding is implemented')


class PriceBreakout:
    name = 'price_breakout'

    def __init__(self, parameters=None):
        self.parameters = parameters or Parameters()

    def evaluate(self, context, candles, as_of):
        bars, p = prepare(candles, as_of), self.parameters
        needed = max(p.entry_lookback+1, p.exit_lookback+1, p.atr_period)
        if len(bars) < needed:
            return Decision((), 'warmup', {'required_bars': needed, 'available_bars': len(bars)})
        current = bars[-1]
        # Both channels EXCLUDE the signal candle.
        entry_bars, exit_bars = bars[-p.entry_lookback-1:-1], bars[-p.exit_lookback-1:-1]
        entry_high = max(b.close if p.entry_reference == 'close' else b.high for b in entry_bars)
        entry_low = min(b.close if p.entry_reference == 'close' else b.low for b in entry_bars)
        exit_low = min(b.close if p.exit_reference == 'close' else b.low for b in exit_bars)
        exit_high = max(b.close if p.exit_reference == 'close' else b.high for b in exit_bars)
        volatility = atr(bars, p.atr_period)[-1]
        measurements = {'entry_high': entry_high, 'entry_low': entry_low,
                        'exit_low': exit_low, 'exit_high': exit_high, 'atr': volatility}
        events = []
        if current.close <= exit_low:
            events.append(event(self.name, p, context, current, 'exit', 'buy', 'opposite_channel_close'))
        if current.close >= exit_high:
            events.append(event(self.name, p, context, current, 'exit', 'sell', 'opposite_channel_close'))
        # Degenerate zero-width entry channel cannot establish either direction.
        if entry_high > entry_low and volatility is not None and volatility > 0:
            if current.close >= entry_high:
                events.append(event(self.name, p, context, current, 'entry', 'buy', 'prior_channel_breakout', p.atr_multiple*volatility))
            elif current.close <= entry_low:
                events.append(event(self.name, p, context, current, 'entry', 'sell', 'prior_channel_breakout', p.atr_multiple*volatility))
        return Decision(tuple(events), 'research_events' if events else 'no_qualifying_event', measurements)
