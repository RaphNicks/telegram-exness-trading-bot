"""Deterministic MATHEMATICAL vectors, not Exness history, mock brokers or performance evidence."""
from dataclasses import replace
import unittest

from exness_bot.technical import Candle, Swing, sma, ema, true_range, atr, confirmed_swings, structure_regime
from exness_bot.strategies import Context, load_strategy
from exness_bot.strategies.ema_crossover import EMACrossover, Parameters as EMAParameters
from exness_bot.strategies.price_breakout import PriceBreakout, Parameters as BreakoutParameters


def vector(values):
    # Abstract unit intervals/prices solely for proving arithmetic/causality.
    return [Candle(i, i+1, x, x+.2, x-.2, x) for i, x in enumerate(values)]


class IndicatorMathChecks(unittest.TestCase):
    def test_sma_and_ema_seed(self):
        self.assertEqual(sma([1, 2, 3, 8], 3), [None, None, 2, 13/3])
        self.assertEqual(ema([1, 2, 3, 8], 3), [None, None, 2, 5])
        self.assertEqual(ema([1, 2], 3), [None, None])

    def test_wilder_atr_gap_and_smoothing(self):
        bars = [Candle(0, 1, 1.5, 2, 1, 1.5), Candle(1, 2, 3.5, 4, 3, 3.5),
                Candle(2, 3, 4, 5, 3, 4)]
        self.assertEqual(true_range(bars), [1, 2.5, 2])
        self.assertEqual(atr(bars, 2), [None, 1.75, 1.875])

    def test_indicator_prefix_invariance(self):
        numbers = [3, 4, 2, 8, 1, 9]
        for p in (2, 3):
            for n in range(1, len(numbers)+1):
                self.assertEqual(ema(numbers[:n], p), ema(numbers, p)[:n])
                self.assertEqual(atr(vector(numbers[:n]), p), atr(vector(numbers), p)[:n])

    def test_invalid_math_inputs_rejected(self):
        for p in (0, -1, 1.5, True):
            with self.subTest(period=p), self.assertRaises(ValueError):
                ema([1, 2], p)
        with self.assertRaises(ValueError):
            sma([float('nan')], 1)

    def test_swing_not_available_before_confirmation(self):
        bars = vector([1, 3, 5, 3, 1])
        self.assertEqual(confirmed_swings(bars, 4), [])
        highs = [s for s in confirmed_swings(bars, 5) if s.kind == 'high']
        self.assertEqual(len(highs), 1)
        self.assertEqual(highs[0].bar_open, 2)
        self.assertEqual(highs[0].available_at, 5)
        extended = vector([1, 3, 5, 3, 1, 8, 9])
        self.assertEqual(confirmed_swings(extended, 4), [])

    def test_structure_regimes_and_insufficient_evidence(self):
        def swings(h, l):
            return [Swing('high', 0, h[0], 1), Swing('low', 1, l[0], 2),
                    Swing('high', 2, h[1], 3), Swing('low', 3, l[1], 4)]
        self.assertEqual(structure_regime([]), 'insufficient_structure')
        self.assertEqual(structure_regime(swings([3, 4], [1, 2])), 'uptrend')
        self.assertEqual(structure_regime(swings([4, 3], [2, 1])), 'downtrend')
        self.assertEqual(structure_regime(swings([4, 3], [1, 2])), 'range_or_transition')


class BaselineStrategyChecks(unittest.TestCase):
    def setUp(self):
        self.context = Context('metadata-resolved-symbol', 'D1')

    def test_registered_defaults_match_specification(self):
        a = load_strategy('ema_crossover').parameters
        b = load_strategy('price_breakout').parameters
        self.assertEqual((a.fast, a.slow, a.atr_period, a.trend_filter_period), (50, 100, 14, None))
        self.assertEqual((b.entry_lookback, b.exit_lookback), (100, 50))
        for pending in ('trend_candle', 'retracement_candle', 'breakout_retest'):
            with self.subTest(strategy=pending), self.assertRaises(NotImplementedError):
                load_strategy(pending)

    def test_ema_cross_event_deduplicates_by_identity(self):
        strategy = EMACrossover(EMAParameters(fast=2, slow=3, atr_period=2))
        bars = vector([5, 4, 3, 2, 3, 5])
        result = strategy.evaluate(self.context, bars, 6)
        entries = [e for e in result.events if e.kind == 'entry']
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].side, 'buy')
        self.assertEqual(entries[0].available_at, 6)
        self.assertGreater(entries[0].stop_distance, 0)
        self.assertEqual(result.events, strategy.evaluate(self.context, bars, 6).events)
        continued = strategy.evaluate(self.context, vector([5, 4, 3, 2, 3, 5, 7]), 7)
        self.assertFalse(any(e.kind == 'entry' for e in continued.events))

    def test_future_and_incomplete_bars_cannot_change_signal(self):
        strategy = EMACrossover(EMAParameters(fast=2, slow=3, atr_period=2))
        bars = vector([5, 4, 3, 2, 3, 5, 7, 1])
        self.assertEqual(strategy.evaluate(self.context, bars[:6], 6), strategy.evaluate(self.context, bars, 6))
        self.assertFalse(any(e.kind == 'entry' for e in strategy.evaluate(self.context, bars, 5).events))

    def test_opposite_exit_not_suppressed_by_optional_filter(self):
        strategy = EMACrossover(EMAParameters(fast=2, slow=3, atr_period=2, trend_filter_period=20))
        bars = vector([100]*20+[4, 3, 2, 3, 5, 7, 9])
        result = strategy.evaluate(self.context, bars, len(bars))
        self.assertEqual(result.measurements['cross'], 'up')
        self.assertGreater(result.measurements['trend_filter_ema'], bars[-1].close)
        self.assertTrue(any(e.kind == 'exit' and e.side == 'sell' for e in result.events))
        self.assertFalse(any(e.kind == 'entry' for e in result.events))
        changed = EMACrossover(replace(strategy.parameters, exit_rule='slow_ema_close'))
        self.assertNotEqual(result.events, changed.evaluate(self.context, bars, len(bars)).events)

    def test_breakout_excludes_signal_bar_and_allows_equality(self):
        strategy = PriceBreakout(BreakoutParameters(entry_lookback=3, exit_lookback=2, atr_period=2))
        bars = vector([1, 3, 2, 4])
        decision = strategy.evaluate(self.context, bars, 4)
        self.assertEqual(decision.measurements['entry_high'], 3)
        self.assertTrue(any(e.kind == 'entry' and e.side == 'buy' for e in decision.events))
        equal = strategy.evaluate(self.context, vector([1, 3, 2, 3]), 4)
        self.assertTrue(any(e.kind == 'entry' and e.side == 'buy' for e in equal.events))
        self.assertEqual(decision, strategy.evaluate(self.context, vector([1, 3, 2, 4, 1]), 4))

    def test_breakout_exit_and_high_low_variant_are_separate(self):
        params = BreakoutParameters(entry_lookback=3, exit_lookback=2, atr_period=2)
        baseline = PriceBreakout(params).evaluate(self.context, vector([1, 3, 2, 3]), 4)
        variation = PriceBreakout(replace(params, entry_reference='high_low')).evaluate(self.context, vector([1, 3, 2, 3]), 4)
        self.assertTrue(any(e.kind == 'entry' for e in baseline.events))
        self.assertFalse(any(e.kind == 'entry' for e in variation.events))
        falling = PriceBreakout(params).evaluate(self.context, vector([4, 3, 2, 1]), 4)
        self.assertTrue(any(e.kind == 'exit' and e.side == 'buy' for e in falling.events))

    def test_warmup_and_degenerate_channel_do_not_create_entries(self):
        strategy = PriceBreakout(BreakoutParameters(entry_lookback=3, exit_lookback=2, atr_period=2))
        self.assertEqual(strategy.evaluate(self.context, vector([1, 2]), 2).reason, 'warmup')
        self.assertFalse(any(e.kind == 'entry' for e in strategy.evaluate(self.context, vector([2, 2, 2, 2]), 4).events))

    def test_invalid_context_and_overlapping_candles_rejected(self):
        with self.assertRaises(ValueError):
            Context('symbol', 'D1', 'crypto')
        with self.assertRaises(ValueError):
            Context('symbol', 'M5')
        with self.assertRaises(ValueError):
            load_strategy('ema_crossover').evaluate(self.context, [Candle(0, 2, 1, 1, 1, 1), Candle(1, 3, 1, 1, 1, 1)], 3)
