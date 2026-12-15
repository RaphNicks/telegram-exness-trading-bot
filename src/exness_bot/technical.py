"""Causal mathematical primitives; no order access and no market-data generation."""
from dataclasses import dataclass
import math
from statistics import fmean


@dataclass(frozen=True)
class Candle:
    open_time: int
    close_time: int  # Explicit broker/schedule boundary, NOT guessed from local timezone.
    open: float
    high: float
    low: float
    close: float

    def validate(self):
        if not all(math.isfinite(t) for t in (self.open_time, self.close_time)) or self.open_time >= self.close_time:
            raise ValueError('Invalid candle interval')
        if not all(math.isfinite(v) and v > 0 for v in (self.open, self.high, self.low, self.close)):
            raise ValueError('Invalid candle prices')
        if not self.low <= min(self.open, self.close) <= max(self.open, self.close) <= self.high:
            raise ValueError('Inconsistent OHLC')


def completed(candles, as_of):
    if not math.isfinite(as_of):
        raise ValueError('Explicit finite decision timestamp required')
    result, previous = [], None
    for candle in candles:
        if not all(math.isfinite(t) for t in (candle.open_time, candle.close_time)) or candle.open_time >= candle.close_time:
            raise ValueError('Invalid candle timestamps')
        if previous is not None and (candle.open_time <= previous.open_time or candle.open_time < previous.close_time):
            raise ValueError('Unordered, duplicate or overlapping candle intervals')
        previous = candle
        if candle.close_time <= as_of:
            candle.validate()
            result.append(candle)
    return result


def period_check(period):
    if isinstance(period, bool) or not isinstance(period, int) or period < 1:
        raise ValueError('Period must be a positive integer')


def sma(values, period):
    period_check(period)
    if not all(math.isfinite(v) for v in values):
        raise ValueError('Nonfinite indicator input')
    result, total = [], 0.0
    for i, value in enumerate(values):
        total += value
        if i >= period:
            total -= values[i-period]
        result.append(total/period if i+1 >= period else None)
    return result


def ema(values, period):
    period_check(period)
    if not all(math.isfinite(v) for v in values):
        raise ValueError('Nonfinite indicator input')
    output = [None]*len(values)
    if len(values) < period:
        return output
    output[period-1] = fmean(values[:period])
    alpha = 2/(period+1)
    for i in range(period, len(values)):
        output[i] = alpha*values[i]+(1-alpha)*output[i-1]
    return output


def true_range(candles):
    output = []
    for i, bar in enumerate(candles):
        bar.validate()
        output.append(bar.high-bar.low if i == 0 else max(bar.high-bar.low,
            abs(bar.high-candles[i-1].close), abs(bar.low-candles[i-1].close)))
    return output


def atr(candles, period=14):
    """Wilder ATR, seeded by arithmetic mean of first period true ranges."""
    period_check(period)
    ranges = true_range(candles)
    output = [None]*len(ranges)
    if len(ranges) >= period:
        output[period-1] = fmean(ranges[:period])
        for i in range(period, len(ranges)):
            output[i] = (output[i-1]*(period-1)+ranges[i])/period
    return output


@dataclass(frozen=True)
class Swing:
    kind: str
    bar_open: int
    price: float
    available_at: int


def confirmed_swings(candles, as_of, left=2, right=2):
    period_check(left)
    period_check(right)
    bars = completed(candles, as_of)
    output = []
    for i in range(left, len(bars)-right):
        neighbours = [bars[j] for j in range(i-left, i+right+1) if j != i]
        if all(bars[i].high > bar.high for bar in neighbours):
            output.append(Swing('high', bars[i].open_time, bars[i].high, bars[i+right].close_time))
        if all(bars[i].low < bar.low for bar in neighbours):
            output.append(Swing('low', bars[i].open_time, bars[i].low, bars[i+right].close_time))
    return output


def structure_regime(swings):
    """Experimental structure-only classifier; insufficient evidence is not a range."""
    highs = [s.price for s in swings if s.kind == 'high']
    lows = [s.price for s in swings if s.kind == 'low']
    if len(highs) < 2 or len(lows) < 2:
        return 'insufficient_structure'
    if highs[-1] > highs[-2] and lows[-1] > lows[-2]:
        return 'uptrend'
    if highs[-1] < highs[-2] and lows[-1] < lows[-2]:
        return 'downtrend'
    return 'range_or_transition'
