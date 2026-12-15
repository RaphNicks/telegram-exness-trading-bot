"""A1: independent EMA crossover research; completed bars only."""
from dataclasses import dataclass
import math

from ..technical import ema, atr, period_check
from .common import Decision, event, prepare


@dataclass(frozen=True)
class Parameters:
    fast: int = 50
    slow: int = 100
    atr_period: int = 14
    atr_multiple: float = 2.0
    trend_filter_period: int | None = None  # 200 is a separate optional experiment.
    exit_rule: str = 'opposite_crossover'
    weekend_policy: str = 'research_hold_with_protective_stop'

    def __post_init__(self):
        for p in (self.fast, self.slow, self.atr_period):
            period_check(p)
        if self.fast >= self.slow or not math.isfinite(self.atr_multiple) or self.atr_multiple <= 0:
            raise ValueError('Invalid EMA/ATR experiment parameters')
        if self.trend_filter_period is not None:
            period_check(self.trend_filter_period)
            if self.trend_filter_period <= self.slow:
                raise ValueError('Long-term filter must exceed slow period')
        if self.exit_rule not in ('opposite_crossover', 'slow_ema_close'):
            raise ValueError('Exit rules must be evaluated as separate variants')
        if self.weekend_policy != 'research_hold_with_protective_stop':
            raise ValueError('Only the documented research weekend rule is implemented')


class EMACrossover:
    name = 'ema_crossover'

    def __init__(self, parameters=None):
        self.parameters = parameters or Parameters()

    def evaluate(self, context, candles, as_of):
        bars, p = prepare(candles, as_of), self.parameters
        needed = max(p.slow+1, p.atr_period, p.trend_filter_period or 0)
        if len(bars) < needed:
            return Decision((), 'warmup', {'required_bars': needed, 'available_bars': len(bars)})
        closes = [b.close for b in bars]
        fast, slow, volatility = ema(closes, p.fast), ema(closes, p.slow), atr(bars, p.atr_period)[-1]
        upward = fast[-2] <= slow[-2] and fast[-1] > slow[-1]
        downward = fast[-2] >= slow[-2] and fast[-1] < slow[-1]
        measurements = {'fast_ema': fast[-1], 'slow_ema': slow[-1], 'atr': volatility,
                        'cross': 'up' if upward else 'down' if downward else None}
        events = []
        if p.exit_rule == 'opposite_crossover' and (upward or downward):
            events.append(event(self.name, p, context, bars[-1], 'exit', 'sell' if upward else 'buy', 'opposite_crossover'))
        elif p.exit_rule == 'slow_ema_close':
            if closes[-1] < slow[-1]:
                events.append(event(self.name, p, context, bars[-1], 'exit', 'buy', 'close_below_slow_ema'))
            elif closes[-1] > slow[-1]:
                events.append(event(self.name, p, context, bars[-1], 'exit', 'sell', 'close_above_slow_ema'))
        if upward or downward:
            side = 'buy' if upward else 'sell'
            allowed = volatility is not None and volatility > 0
            if p.trend_filter_period:
                trend = ema(closes, p.trend_filter_period)[-1]
                measurements['trend_filter_ema'] = trend
                allowed &= closes[-1] > trend if upward else closes[-1] < trend
            if p.exit_rule == 'slow_ema_close':
                allowed &= closes[-1] > slow[-1] if upward else closes[-1] < slow[-1]
            if allowed:
                events.append(event(self.name, p, context, bars[-1], 'entry', side,
                                    'confirmed_ema_crossover', p.atr_multiple*volatility))
        return Decision(tuple(events), 'research_events' if events else 'no_qualifying_event', measurements)
