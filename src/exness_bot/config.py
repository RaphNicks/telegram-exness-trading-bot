from dataclasses import dataclass, field
from pathlib import Path
import math
import os


@dataclass(frozen=True)
class Settings:
    state_dir: Path = Path("var")
    owner_id: int = 0
    token: str = field(default="", repr=False)
    expected_login: int = 0
    expected_server: str = ""
    terminal_path: str = ""
    risk_per_trade: float = .01
    daily_loss_limit: float = .03
    max_open_risk: float = .03
    max_positions: int = 3
    max_per_symbol: int = 1
    max_quote_age: float = 15
    max_spread_fraction: float = .002
    magic: int = 820261215

    def __post_init__(self):
        for name in ("risk_per_trade", "daily_loss_limit", "max_open_risk"):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0 < value <= .03:
                raise ValueError(f"{name} must be finite and in (0, .03]")
        for name in ("max_quote_age", "max_spread_fraction"):
            if not math.isfinite(getattr(self, name)) or getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive and finite")
        if not 1 <= self.max_per_symbol <= self.max_positions <= 3:
            raise ValueError("position limits must satisfy 1 <= per-symbol <= total <= 3")
        if self.owner_id < 0 or self.expected_login < 0:
            raise ValueError("IDs cannot be negative")

    @classmethod
    def from_env(cls):
        if os.getenv("BOT_LIVE_TRADING", "false").lower() not in ("false", "0", "no"):
            raise ValueError("Live trading is prohibited in this build")
        return cls(
            state_dir=Path(os.getenv("BOT_STATE_DIR", "var")),
            owner_id=int(os.getenv("TELEGRAM_OWNER_ID", "0")),
            token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            expected_login=int(os.getenv("MT5_EXPECTED_LOGIN", "0")),
            expected_server=os.getenv("MT5_EXPECTED_SERVER", ""),
            terminal_path=os.getenv("MT5_TERMINAL_PATH", ""),
            risk_per_trade=float(os.getenv("BOT_RISK_PER_TRADE", ".01")),
            daily_loss_limit=float(os.getenv("BOT_DAILY_LOSS_LIMIT", ".03")),
            max_open_risk=float(os.getenv("BOT_MAX_OPEN_RISK", ".03")),
            max_positions=int(os.getenv("BOT_MAX_POSITIONS", "3")),
            max_per_symbol=int(os.getenv("BOT_MAX_PER_SYMBOL", "1")),
            max_quote_age=float(os.getenv("BOT_MAX_QUOTE_AGE_SECONDS", "15")),
            max_spread_fraction=float(os.getenv("BOT_MAX_SPREAD_FRACTION", ".002")),
        )
