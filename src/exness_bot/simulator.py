"""Strict, offline, synchronized-bar linear-contract portfolio simulator.

No broker calls. Historical execution/conversion facts must be supplied explicitly.
Not an order-execution service, live strategy or proof of a trading edge.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_FLOOR
from datetime import datetime, timezone
import math


class SimulationRejected(ValueError):
    pass


def finite_positive(*values):
    if any(not math.isfinite(v) or v <= 0 for v in values):
        raise SimulationRejected('Missing/nonpositive/nonfinite historical valuation input')


def grid(value, step):
    return math.isclose(value/step, round(value/step), rel_tol=0, abs_tol=1e-6)


@dataclass(frozen=True)
class ExecutionBar:
    # Bid OHLC; timestamps are UTC bar opens, all symbols use one synchronized grid.
    symbol: str
    time: int
    seconds: int
    open: float
    high: float
    low: float
    close: float
    spread: float                 # Price units, assumed constant within the bar.
    tick_size: float
    contract_size: float         # Profit-currency units per 1 price-unit move per lot.
    volume_min: float
    volume_max: float
    volume_step: float
    minimum_stop_distance: float
    margin_per_lot: float        # Account currency, explicit historical/model input.
    conversion_open: float      # Account currency per profit-currency unit.
    conversion_close: float
    conversion_loss_bound: float # Conservative within-bar upper bound.
    conversion_profit_bound: float # Conservative within-bar lower bound.
    commission_per_lot_side: float # Account currency.
    carry_long_per_lot: float    # Signed account-currency cash adjustment THIS bar.
    carry_short_per_lot: float
    slippage: float              # Adverse price units per fill, explicitly modeled.
    future_cost_reserve_per_lot: float # Extra risk reserve, not a cash debit.
    facts_source: str

    def validate(self):
        finite_positive(self.open, self.high, self.low, self.close, self.tick_size,
            self.contract_size, self.volume_min, self.volume_max, self.volume_step,
            self.margin_per_lot, self.conversion_open, self.conversion_close,
            self.conversion_loss_bound, self.conversion_profit_bound)
        for field in ('spread', 'minimum_stop_distance', 'commission_per_lot_side', 'slippage', 'future_cost_reserve_per_lot'):
            value = getattr(self, field)
            if not math.isfinite(value) or value < 0:
                raise SimulationRejected('Invalid explicit cost/stop input')
        if not all(math.isfinite(v) for v in (self.carry_long_per_lot, self.carry_short_per_lot)):
            raise SimulationRejected('Missing historical carry adjustment')
        if self.seconds <= 0 or self.time % self.seconds or not self.facts_source.strip():
            raise SimulationRejected('Invalid time grid or undocumented facts source')
        if not self.low <= min(self.open, self.close) <= max(self.open, self.close) <= self.high:
            raise SimulationRejected('Invalid bid OHLC')
        if self.volume_min > self.volume_max or not grid(self.volume_min, self.volume_step):
            raise SimulationRejected('Unsupported volume bounds/grid')
        if not self.conversion_profit_bound <= min(self.conversion_open, self.conversion_close) <= max(self.conversion_open, self.conversion_close) <= self.conversion_loss_bound:
            raise SimulationRejected('Conversion bounds do not contain observed rates')


@dataclass(frozen=True)
class Proposal:
    id: str
    symbol: str
    signal_bar_open: int
    signal_bar_close: int
    entry_time: int
    side: str
    stop: float
    target: float
    max_holding_bars: int


@dataclass
class SimPosition:
    proposal: Proposal
    entry: float
    volume: float
    initial_risk: float
    contract_size: float
    held_bars: int = 0
    opening_commission: float = 0
    carry: float = 0


class PortfolioSimulator:
    def __init__(self, initial_equity, settings):
        finite_positive(initial_equity)
        self.cash = initial_equity
        self.initial_equity = initial_equity
        self.settings = settings
        self.positions = {}
        self.trades, self.rejections, self.equity_curve = [], [], []
        self.day = None
        self.day_equity = None
        self.daily_loss_latched = False
        self.margin_deficit_observed = False

    @staticmethod
    def value(position, price, rate):
        side = 1 if position.proposal.side == 'buy' else -1
        return side*(price-position.entry)*position.contract_size*position.volume*rate

    def mark(self, bars, at_close):
        equity = self.cash
        for symbol, position in self.positions.items():
            b = bars[symbol]
            if position.contract_size != b.contract_size:
                raise SimulationRejected('Contract changed while holding: corporate/contract adjustment policy required')
            price = b.close if at_close else b.open
            if position.proposal.side == 'sell':
                price += b.spread
            equity += self.value(position, price, b.conversion_close if at_close else b.conversion_open)
        return equity

    def remaining_risk(self, bars):
        total = 0
        for symbol, position in self.positions.items():
            b = bars[symbol]
            side = 1 if position.proposal.side == 'buy' else -1
            mark = b.open + (b.spread if side == -1 else 0)
            exit_at_stop = position.proposal.stop-side*b.slippage
            total += max(0, side*(mark-exit_at_stop))*position.contract_size*position.volume*b.conversion_loss_bound
            total += position.volume*(b.commission_per_lot_side+b.future_cost_reserve_per_lot)
        return total

    def reject(self, proposal, reason):
        self.rejections.append({'proposal_id': proposal.id, 'symbol': proposal.symbol,
                                'entry_time': proposal.entry_time, 'reason': reason})

    def enter(self, p, bars):
        b, s = bars[p.symbol], self.settings
        if p.side not in ('buy', 'sell') or not p.id or p.max_holding_bars < 1:
            self.reject(p, 'invalid_proposal')
            return
        finite_positive(p.stop, p.target)
        if p.signal_bar_close != p.entry_time or p.signal_bar_open+b.seconds != p.signal_bar_close:
            self.reject(p, 'not_next_bar_entry_from_completed_signal')
            return
        if not grid(p.stop, b.tick_size) or not grid(p.target, b.tick_size):
            self.reject(p, 'stop_target_off_tick_grid')
            return
        if p.symbol in self.positions or len(self.positions) >= s.max_positions:
            self.reject(p, 'duplicate_or_position_limit')
            return
        if self.daily_loss_latched:
            self.reject(p, 'daily_loss_latched')
            return
        if b.spread/b.open > s.max_spread_fraction:
            self.reject(p, 'spread_limit')
            return
        side = 1 if p.side == 'buy' else -1
        quote = b.open+(b.spread if side == 1 else 0)
        entry = quote+side*b.slippage
        # Fills round adversely, including slippage, to the execution tick grid.
        entry = (math.ceil(entry/b.tick_size) if side == 1 else math.floor(entry/b.tick_size))*b.tick_size
        stop_ref = b.open if side == 1 else b.open+b.spread
        if (side*(entry-p.stop) <= 0 or side*(p.target-entry) <= 0 or
                side*(stop_ref-p.stop) <= 0 or
                side*(stop_ref-p.stop) < b.minimum_stop_distance or
                side*(p.target-stop_ref) < b.minimum_stop_distance):
            self.reject(p, 'invalid_stop_target_distance_or_direction')
            return
        equity = self.mark(bars, False)
        if equity <= self.day_equity*(1-s.daily_loss_limit):
            self.daily_loss_latched = True
            self.reject(p, 'daily_loss_after_current_marks')
            return
        if equity <= 0:
            self.reject(p, 'equity_nonpositive')
            return
        budget = equity*s.risk_per_trade
        if self.remaining_risk(bars)+budget > equity*s.max_open_risk+1e-9:
            self.reject(p, 'insufficient_aggregate_budget_for_required_1pct_trade')
            return
        stop_fill = p.stop-side*b.slippage
        stop_fill = (math.floor(stop_fill/b.tick_size) if side == 1 else math.ceil(stop_fill/b.tick_size))*b.tick_size
        if stop_fill <= 0:
            self.reject(p, 'nonpositive_modeled_stop_fill')
            return
        unit_risk = side*(entry-stop_fill)*b.contract_size*b.conversion_loss_bound + 2*b.commission_per_lot_side+b.future_cost_reserve_per_lot
        if budget <= 0:
            self.reject(p, 'aggregate_risk_limit')
            return
        step = Decimal(str(b.volume_step))
        volume = float((Decimal(str(min(budget/unit_risk, b.volume_max)))/step).to_integral_value(rounding=ROUND_FLOOR)*step)
        if volume < b.volume_min:
            self.reject(p, 'below_minimum_volume')
            return
        margin = sum(pos.volume*bars[sym].margin_per_lot for sym, pos in self.positions.items())
        exit_mark = b.open+(b.spread if side == -1 else 0)
        immediate_price_cost = max(0, side*(entry-exit_mark))*b.contract_size*b.conversion_loss_bound
        if volume*(b.margin_per_lot+b.commission_per_lot_side+immediate_price_cost) > equity-margin:
            self.reject(p, 'insufficient_margin_after_entry_commission')
            return
        commission = volume*b.commission_per_lot_side
        self.cash -= commission
        self.positions[p.symbol] = SimPosition(p, entry, volume, unit_risk*volume,
                                              b.contract_size, opening_commission=commission)

    def exit(self, symbol, bar, price, reason, ambiguous=False):
        position = self.positions.pop(symbol)
        side = 1 if position.proposal.side == 'buy' else -1
        fill = price-side*bar.slippage
        fill = (math.floor(fill/bar.tick_size) if side == 1 else math.ceil(fill/bar.tick_size))*bar.tick_size
        if fill <= 0:
            raise SimulationRejected('Nonpositive simulated exit after adverse slippage')
        # Conservative intrabar conversion bound; close exits have known close conversion.
        raw = side*(fill-position.entry)
        rate = bar.conversion_close if reason in ('time_exit', 'end_of_interval') else (
            bar.conversion_profit_bound if raw >= 0 else bar.conversion_loss_bound)
        gross = self.value(position, fill, rate)
        commission = bar.commission_per_lot_side*position.volume
        self.cash += gross-commission
        net = gross-commission-position.opening_commission+position.carry
        self.trades.append({'proposal_id': position.proposal.id, 'symbol': symbol,
            'side': position.proposal.side, 'entry_time': position.proposal.entry_time,
            'exit_bar_open': bar.time, 'exit_recorded_at_bar_end': bar.time+bar.seconds,
            'entry': position.entry, 'exit': fill, 'volume': position.volume,
            'initial_modeled_risk': position.initial_risk, 'gross_account_pnl': gross,
            'commission': position.opening_commission+commission, 'carry': position.carry,
            'net_account_pnl': net, 'net_r': net/position.initial_risk,
            'reason': reason, 'ambiguous': ambiguous, 'facts_source': bar.facts_source})

    def run(self, frames, proposals):
        """frames: chronological list of {symbol: ExecutionBar}; proposals keyed entry_time.

        One timeframe per run, multiple synchronized symbols. Dataset gaps must be
        repaired with real observations or explicitly excluded as separate intervals.
        No invented bars or liquidation at a hindsight-selected pre-gap close.
        """
        if self.equity_curve or self.trades or self.positions:
            raise SimulationRejected('Use a fresh simulator instance for each run')
        if not frames:
            raise SimulationRejected('No historical execution frames')
        universe = set(frames[0])
        if not universe:
            raise SimulationRejected('Empty universe')
        times, seconds = [], None
        for frame in frames:
            if set(frame) != universe:
                raise SimulationRejected('Unsynchronized/missing symbol frame')
            timestamps = set()
            for symbol, bar in frame.items():
                bar.validate()
                if bar.symbol != symbol:
                    raise SimulationRejected('Symbol/frame mismatch')
                seconds = bar.seconds if seconds is None else seconds
                if bar.seconds != seconds:
                    raise SimulationRejected('Mixed timeframes require separate portfolio runs')
                timestamps.add(bar.time)
            if len(timestamps) != 1:
                raise SimulationRejected('Unsynchronized symbol times')
            t = timestamps.pop()
            if times and t-times[-1] != seconds:
                raise SimulationRejected('Missing/duplicate/out-of-order frames: no fabricated prices permitted')
            times.append(t)
        # Prevalidate all proposal geometry/time provenance; never partially score bad input.
        seen = set()
        known_times = set(times)
        previous_times = dict(zip(times[1:], times[:-1]))
        for t, ps in proposals.items():
            if t not in known_times:
                raise SimulationRejected('Proposal entry outside observed interval')
            for p in ps:
                if p.id in seen or p.entry_time != t or p.symbol not in universe:
                    raise SimulationRejected('Duplicate proposal or symbol/time mismatch')
                if previous_times.get(t) != p.signal_bar_open or p.signal_bar_close != t:
                    raise SimulationRejected('Proposal source bar is not the preceding observed closed bar')
                seen.add(p.id)
        for index, frame in enumerate(frames):
            t = times[index]
            day = datetime.fromtimestamp(t, timezone.utc).date().isoformat()
            opening_equity = self.mark(frame, False)
            if day != self.day:
                self.day, self.day_equity, self.daily_loss_latched = day, opening_equity, False
            if opening_equity <= self.day_equity*(1-self.settings.daily_loss_limit):
                self.daily_loss_latched = True
            # Deterministic ordering is declared; no future fills/results at this bar are used.
            for proposal in sorted(proposals.get(t, []), key=lambda p: (p.symbol, p.id)):
                self.enter(proposal, frame)
            for symbol in list(self.positions):
                position, bar = self.positions[symbol], frame[symbol]
                p = position.proposal
                side = 1 if p.side == 'buy' else -1
                adjustment = bar.spread if side == -1 else 0
                op, high, low = bar.open+adjustment, bar.high+adjustment, bar.low+adjustment
                stop_gap = op <= p.stop if side == 1 else op >= p.stop
                target_gap = op >= p.target if side == 1 else op <= p.target
                hit_stop = low <= p.stop if side == 1 else high >= p.stop
                hit_target = high >= p.target if side == 1 else low <= p.target
                # A documented bar cash adjustment is charged only when held at bar open,
                # not to a position just entered. Input must encode the correct rollover bar.
                if p.entry_time < t:
                    carry = position.volume*(bar.carry_long_per_lot if side == 1 else bar.carry_short_per_lot)
                    position.carry += carry
                    self.cash += carry
                position.held_bars += 1
                if stop_gap:
                    self.exit(symbol, bar, op, 'stop_gap')
                elif target_gap:
                    self.exit(symbol, bar, p.target, 'target_gap_no_improvement')
                elif hit_stop:
                    self.exit(symbol, bar, p.stop, 'stop', ambiguous=hit_target)
                elif hit_target:
                    self.exit(symbol, bar, p.target, 'target')
                elif position.held_bars >= p.max_holding_bars:
                    self.exit(symbol, bar, bar.close+adjustment, 'time_exit')
                elif index == len(frames)-1:
                    self.exit(symbol, bar, bar.close+adjustment, 'end_of_interval')
            closing_equity = self.mark(frame, True)
            if closing_equity <= self.day_equity*(1-self.settings.daily_loss_limit):
                self.daily_loss_latched = True
            margin = sum(p.volume*frame[s].margin_per_lot for s, p in self.positions.items())
            self.margin_deficit_observed |= closing_equity < margin
            self.equity_curve.append({'time': t+seconds, 'bar_open_time': t, 'opening_equity': opening_equity, 'cash': self.cash, 'equity': closing_equity,
                'modeled_margin': margin, 'open_positions': len(self.positions),
                'daily_loss_latched': self.daily_loss_latched})
        peak = self.initial_equity
        drawdown = 0
        for point in self.equity_curve:
            peak = max(peak, point['equity'])
            drawdown = max(drawdown, (peak-point['equity'])/peak)
        return {'initial_equity': self.initial_equity, 'ending_cash': self.cash,
            'net_account_pnl': self.cash-self.initial_equity, 'trades': self.trades,
            'rejections': self.rejections, 'equity_curve': self.equity_curve,
            'bar_close_max_drawdown_fraction': drawdown,
            'margin_deficit_observed_no_broker_stopout_model': self.margin_deficit_observed,
            'strategy_approved': False}
