from datetime import datetime, timezone
import math

TIMEFRAME_SECONDS = {"D1": 86400, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400}


def closed_bars(rows, timeframe, now=None):
    """Validate chronological OHLC; discard the currently forming candle.

    Gaps are reported, never filled with invented prices.
    """
    seconds = TIMEFRAME_SECONDS[timeframe]
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        raise ValueError('now must be timezone-aware')
    cutoff = moment.timestamp()
    rows = list(rows)
    output, gaps, previous = [], [], None
    for index, row in enumerate(rows):
        timestamp = int(row["time"])
        o, h, l, c = (float(row[k]) for k in ("open", "high", "low", "close"))
        if not all(math.isfinite(v) and v > 0 for v in (o, h, l, c)) or not l <= min(o, c) <= max(o, c) <= h:
            raise ValueError("Invalid OHLC")
        if previous is not None:
            if timestamp <= previous:
                raise ValueError("Duplicate or unordered bars")
            if timestamp - previous != seconds:
                gaps.append((previous, timestamp))
        previous = timestamp
        # Broker D1 boundaries may shift with DST. Without a schedule, a daily
        # candle is conservatively confirmed by the next observed bar opening.
        complete = (index+1 < len(rows) and int(rows[index+1]['time']) <= cutoff) if timeframe == 'D1' else timestamp+seconds <= cutoff
        if complete:
            output.append(row)
    return output, gaps
