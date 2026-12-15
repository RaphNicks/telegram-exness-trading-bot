"""Official MT5 read-only integration. No order_send path exists in this milestone."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import math
import re
import time


class BrokerError(RuntimeError):
    pass


@dataclass(frozen=True)
class Discovery:
    symbol: str
    eligible: bool
    reason: str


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
        if "exness" not in account.company.casefold():
            raise BrokerError("Account broker is not identified as Exness")
        if not account.trade_allowed or not account.trade_expert:
            raise BrokerError("Account does not permit expert trading")
        return account

    def quote(self, symbol):
        tick = self.api.symbol_info_tick(symbol)
        if tick is None:
            raise BrokerError("Missing quote")
        values = (tick.bid, tick.ask, tick.time)
        if not all(math.isfinite(v) for v in values) or not 0 < tick.bid <= tick.ask:
            raise BrokerError("Invalid quote")
        age = time.time() - tick.time
        if not 0 <= age <= self.settings.max_quote_age:
            raise BrokerError("Stale or future quote")
        return tick

    def discover(self):
        self.account()
        symbols = self.api.symbols_get()
        if symbols is None:
            raise BrokerError("Instrument query failed")
        results = []
        for symbol in symbols:
            # Conservative broker metadata classification; names alone are never evidence.
            metadata = " ".join((symbol.path or "", symbol.description or ""))
            if not re.search(r"\b(?:crypto(?:currency|currencies)?|cryptos)\b", metadata, re.I):
                reason = "Unclassified: no explicit cryptocurrency metadata; investigate"
            elif symbol.trade_mode != self.api.SYMBOL_TRADE_MODE_FULL:
                reason = "Not fully tradable"
            elif not self.api.symbol_select(symbol.name, True):
                reason = "Cannot select instrument"
            elif any(not math.isfinite(v) or v <= 0 for v in (
                    symbol.volume_min, symbol.volume_max, symbol.volume_step,
                    symbol.trade_tick_size, symbol.trade_contract_size)):
                reason = "Invalid contract specifications"
            else:
                try:
                    self.quote(symbol.name)
                    # Python MT5 lacks a portable session-calendar API: do not infer
                    # current market-open status from a fresh tick alone.
                    reason = "Candidate only: trading session not verified"
                except BrokerError as exc:
                    reason = str(exc)
            results.append(Discovery(symbol.name, False, reason))
        return results

    def positions(self):
        self.account()
        positions = self.api.positions_get()
        if positions is None:
            raise BrokerError("Position query failed")
        return [p for p in positions if p.magic == self.settings.magic and
                p.comment.startswith("TEB:")]

    def bars(self, symbol, timeframe, start, end):
        self.account()
        if start.tzinfo is None or end.tzinfo is None or start >= end:
            raise ValueError("Provide an ordered timezone-aware interval")
        mapping = {name: getattr(self.api, 'TIMEFRAME_' + name) for name in ("M5", "M15", "M30", "H1", "H4")}
        if timeframe not in mapping:
            raise ValueError("Unsupported timeframe")
        data = self.api.copy_rates_range(symbol, mapping[timeframe], start, end)
        if data is None:
            raise BrokerError("Historical data unavailable")
        return data

    def shutdown(self):
        self.api.shutdown()
