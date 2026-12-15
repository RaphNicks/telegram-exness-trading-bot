"""Inspectable Forex research registry. Unimplemented families never fall back to another rule."""
import json
from pathlib import Path

from .common import Context, Decision, Event
from .ema_crossover import EMACrossover, Parameters as EMAParameters
from .price_breakout import PriceBreakout, Parameters as BreakoutParameters

CATALOG = {
    'ema_crossover': 'research_implemented_unvalidated',
    'price_breakout': 'research_implemented_unvalidated',
    'trend_candle': 'specified_not_implemented',
    'retracement_candle': 'specified_not_implemented',
    'breakout_retest': 'specified_not_implemented',
}


def load_strategy(name, configuration=None):
    path = Path(configuration) if configuration else Path(__file__).with_name('forex_parameters.json')
    config = json.loads(path.read_text(encoding='utf-8'))
    if name == 'ema_crossover':
        return EMACrossover(EMAParameters(**config[name]))
    if name == 'price_breakout':
        return PriceBreakout(BreakoutParameters(**config[name]))
    raise NotImplementedError(f'{name}: not implemented; no implicit strategy substitution')


def describe():
    return {'market': 'forex', 'catalog': CATALOG,
            'default_parameters': json.loads(Path(__file__).with_name('forex_parameters.json').read_text(encoding='utf-8')),
            'execution_enabled': False, 'historical_validation': 'NOT RUN ON EXNESS FOREX DATA'}
