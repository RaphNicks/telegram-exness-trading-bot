from dataclasses import dataclass, field
from pathlib import Path
import math
import os

from .markets import FOREX_TIMEFRAMES, CRYPTO_TIMEFRAMES

STRATEGIES = ('ema_crossover', 'price_breakout', 'trend_candle', 'retracement_candle', 'breakout_retest')


def boolean(name, default):
    raw = os.getenv(name, str(default)).lower().strip()
    if raw not in ('true', 'false', '1', '0', 'yes', 'no'):
        raise ValueError(f'{name} must be an explicit boolean')
    return raw in ('true', '1', 'yes')


def items(name, default=()):
    return tuple(value.strip() for value in os.getenv(name, ','.join(default)).split(',') if value.strip())


@dataclass(frozen=True)
class MarketSettings:
    enabled: bool = True
    timeframes: tuple[str, ...] = FOREX_TIMEFRAMES
    strategy: str = 'ema_crossover'
    symbols: tuple[str, ...] = ()  # Empty = dynamically discover, NOT a guessed default pair.
    excluded_symbols: tuple[str, ...] = ()
    max_spread_fraction: float = .002  # Legacy ceiling, NOT a validated Forex trading threshold.

    def __post_init__(self):
        if not self.timeframes or any(tf not in FOREX_TIMEFRAMES for tf in self.timeframes):
            raise ValueError('Research timeframes must be D1/H4/H1/M15')
        if len(set(self.timeframes)) != len(self.timeframes) or self.strategy not in STRATEGIES:
            raise ValueError('Invalid timeframe/strategy configuration')
        if not math.isfinite(self.max_spread_fraction) or not 0 < self.max_spread_fraction < 1:
            raise ValueError('Invalid market-specific spread ceiling')


@dataclass(frozen=True)
class Settings:
    state_dir: Path = Path('var')
    owner_id: int = 0
    token: str = field(default='', repr=False)
    expected_login: int = 0
    expected_server: str = ''
    terminal_path: str = ''
    forex: MarketSettings = field(default_factory=MarketSettings)
    crypto: MarketSettings = field(default_factory=lambda: MarketSettings(enabled=False, timeframes=CRYPTO_TIMEFRAMES))
    risk_per_trade: float = .01
    daily_loss_limit: float = .03
    max_open_risk: float = .03
    max_positions: int = 3
    max_per_symbol: int = 1
    max_quote_age: float = 15
    max_spread_fraction: float = .002  # Legacy pure-risk/simulator ceiling; not new Forex approval.
    magic: int = 820261215

    def __post_init__(self):
        if not math.isfinite(self.risk_per_trade) or self.risk_per_trade != .01:
            raise ValueError('Initial demo risk per trade must remain exactly 1%')
        for name in ('daily_loss_limit', 'max_open_risk'):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0 < value <= .03:
                raise ValueError(f'{name} must be finite and in (0, .03]')
        for name in ('max_quote_age', 'max_spread_fraction'):
            if not math.isfinite(getattr(self, name)) or getattr(self, name) <= 0:
                raise ValueError(f'{name} must be positive and finite')
        if not 1 <= self.max_per_symbol <= self.max_positions <= 3:
            raise ValueError('position limits must satisfy 1 <= per-symbol <= total <= 3')
        if self.owner_id < 0 or self.expected_login < 0:
            raise ValueError('IDs cannot be negative')

    @classmethod
    def from_env(cls):
        if boolean('BOT_LIVE_TRADING', False):
            raise ValueError('Live trading is prohibited')
        def market(name, enabled, timeframes):
            prefix = 'BOT_'+name.upper()+'_'
            return MarketSettings(enabled=boolean(prefix+'ENABLED', enabled),
                timeframes=items(prefix+'TIMEFRAMES', timeframes), strategy=os.getenv(prefix+'STRATEGY', 'ema_crossover'),
                symbols=items(prefix+'SYMBOLS'), excluded_symbols=items(prefix+'EXCLUDED_SYMBOLS'),
                max_spread_fraction=float(os.getenv(prefix+'MAX_SPREAD_FRACTION', '.002')))
        return cls(
            state_dir=Path(os.getenv('BOT_STATE_DIR', 'var')),
            owner_id=int(os.getenv('TELEGRAM_OWNER_ID', '0')), token=os.getenv('TELEGRAM_BOT_TOKEN', ''),
            expected_login=int(os.getenv('MT5_EXPECTED_LOGIN', '0')),
            expected_server=os.getenv('MT5_EXPECTED_SERVER', ''), terminal_path=os.getenv('MT5_TERMINAL_PATH', ''),
            forex=market('forex', True, FOREX_TIMEFRAMES), crypto=market('crypto', False, CRYPTO_TIMEFRAMES),
            risk_per_trade=float(os.getenv('BOT_RISK_PER_TRADE', '.01')),
            daily_loss_limit=float(os.getenv('BOT_DAILY_LOSS_LIMIT', '.03')),
            max_open_risk=float(os.getenv('BOT_MAX_OPEN_RISK', '.03')),
            max_positions=int(os.getenv('BOT_MAX_POSITIONS', '3')),
            max_per_symbol=int(os.getenv('BOT_MAX_PER_SYMBOL', '1')),
            max_quote_age=float(os.getenv('BOT_MAX_QUOTE_AGE_SECONDS', '15')),
            max_spread_fraction=float(os.getenv('BOT_MAX_SPREAD_FRACTION', '.002')))
