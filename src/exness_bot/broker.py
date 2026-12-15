"""Official MT5 read-only integration. No order_send path exists in this milestone."""
from dataclasses import dataclass
import math
import time

from .markets import classify, exclusion, priority
from .market_data import TIMEFRAME_SECONDS


class BrokerError(RuntimeError):
    pass


@dataclass(frozen=True)
class Discovery:
    symbol: str
    eligible: bool
    reason: str
    market: str = "unknown"
    data_candidate: bool = False


class MT5Broker:
    def __init__(self, api, settings):
        self.api, self.settings = api, settings

    def connect(self):
        if not self.settings.expected_login or not self.settings.expected_server:
            raise BrokerError("Expected demo login and server must be configured")
        args = {"path": self.settings.terminal_path} if self.settings.terminal_path else {}
        if not self.api.initialize(**args):
            raise BrokerError("MT5 initialization failed; inspect local terminal")
        try:
            return self.account()
        except Exception:
            self.api.shutdown()
            raise

    def account(self):
        terminal = self.api.terminal_info()
        account = self.api.account_info()
        if not terminal or not terminal.connected or account is None:
            raise BrokerError("MT5 disconnected")
        if account.trade_mode != self.api.ACCOUNT_TRADE_MODE_DEMO:
            raise BrokerError("Only DEMO accounts are permitted")
        if (account.login != self.settings.expected_login or
                account.server != self.settings.expected_server):
            raise BrokerError("Account identity mismatch")
        if "exness" not in (account.company or "").casefold():
            raise BrokerError("Account broker is not identified as Exness")
        return account

    def quote(self, symbol):
        self.account()
        tick = self.api.symbol_info_tick(symbol)
        if tick is None:
            raise BrokerError("Missing quote")
        values = (tick.bid, tick.ask, tick.time)
        if not all(math.isfinite(v) for v in values) or not 0 < tick.bid <= tick.ask:
            raise BrokerError("Invalid quote")
        age = time.time() - tick.time
        if not 0 <= age <= self.settings.max_quote_age:
            raise BrokerError("Stale or future quote")
        self.account()
        return tick

    def discover(self):
        self.account()
        symbols = self.api.symbols_get()
        if symbols is None:
            raise BrokerError("Instrument query failed")
        results = []
        for symbol in sorted(symbols, key=lambda item: priority(item._asdict())):
            classification = classify(symbol._asdict())
            reason = exclusion(classification, symbol.name, self.settings)
            candidate = False
            if reason:
                pass
            elif symbol.trade_mode != self.api.SYMBOL_TRADE_MODE_FULL:
                reason = "Not fully tradable"
            elif not self.api.symbol_select(symbol.name, True):
                reason = "Cannot select instrument"
            elif any(not math.isfinite(v) or v <= 0 for v in (
                    symbol.volume_min, symbol.volume_max, symbol.volume_step,
                    symbol.trade_tick_size, symbol.trade_contract_size, symbol.point)):
                reason = "Invalid contract specifications"
            else:
                try:
                    tick = self.quote(symbol.name)
                    if (tick.ask-tick.bid)/tick.bid > getattr(self.settings, classification.market).max_spread_fraction:
                        reason = 'Market-specific spread ceiling exceeded'
                    else:
                        candidate = True
                        reason = "Data candidate only: broker session schedule and strategy approval unverified"
                except BrokerError as exc:
                    reason = str(exc)
            results.append(Discovery(symbol.name, False, reason, classification.market, candidate))
        self.account()
        return results

    def positions(self):
        self.account()
        positions = self.api.positions_get()
        if positions is None:
            raise BrokerError("Position query failed")
        self.account()
        return [p for p in positions if p.magic == self.settings.magic and
                (p.comment or "").startswith("TEB:")]

    def bars(self, symbol, timeframe, start, end):
        self.account()
        if start.tzinfo is None or end.tzinfo is None or start >= end:
            raise ValueError("Provide an ordered timezone-aware interval")
        mapping = {name: getattr(self.api, 'TIMEFRAME_' + name) for name in TIMEFRAME_SECONDS}
        if timeframe not in mapping:
            raise ValueError("Unsupported timeframe")
        data = self.api.copy_rates_range(symbol, mapping[timeframe], start, end)
        if data is None:
            raise BrokerError("Historical data unavailable")
        self.account()
        return data

    def shutdown(self):
        self.api.shutdown()

    def all_positions(self):
        self.account()
        value = self.api.positions_get()
        if value is None:
            raise BrokerError("Position query failed; state is unknown")
        self.account()
        return tuple(value)

    def pending_orders(self):
        self.account()
        value = self.api.orders_get()
        if value is None:
            raise BrokerError("Pending order query failed; state is unknown")
        self.account()
        return tuple(value)

    def deal_history(self, start, end):
        self.account()
        value = self.api.history_deals_get(start, end)
        if value is None:
            raise BrokerError("Deal history query failed; state is unknown")
        self.account()
        return tuple(value)

    def order_history(self, start, end):
        self.account()
        value = self.api.history_orders_get(start, end)
        if value is None:
            raise BrokerError("Order history query failed; state is unknown")
        self.account()
        return tuple(value)

    def position_risk(self, position):
        """Broker-valued remaining price loss to SL, excluding unverified future fees.

        This observation is not an independent execution approval.
        """
        self.account()
        if position.type not in (self.api.POSITION_TYPE_BUY, self.api.POSITION_TYPE_SELL):
            raise BrokerError("Unsupported position side")
        if not math.isfinite(position.volume) or position.volume <= 0 or not math.isfinite(position.sl) or position.sl <= 0:
            raise BrokerError("Position missing valid volume or stop")
        tick = self.quote(position.symbol)
        buy = position.type == self.api.POSITION_TYPE_BUY
        current = tick.bid if buy else tick.ask
        if (buy and position.sl >= current) or (not buy and position.sl <= current):
            raise BrokerError("Stop is on or beyond the current executable quote")
        value = self.api.order_calc_profit(
            self.api.ORDER_TYPE_BUY if buy else self.api.ORDER_TYPE_SELL,
            position.symbol, position.volume, current, position.sl)
        if value is None or not math.isfinite(value) or value > 0:
            raise BrokerError("Cannot value remaining stop risk in account currency")
        self.account()
        return -value

    def ticks(self, symbol, start, end):
        self.account()
        if start.tzinfo is None or end.tzinfo is None or start >= end:
            raise ValueError("Provide an ordered timezone-aware interval")
        value = self.api.copy_ticks_range(symbol, start, end, self.api.COPY_TICKS_ALL)
        if value is None:
            raise BrokerError("Historical ticks unavailable")
        self.account()
        return value
