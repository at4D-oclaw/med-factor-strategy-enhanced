"""因子计算单元测试"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.factors import (
    returns,
    volatility,
    volume_trend,
    ma_distance,
    breakout_strength,
    trend_consistency,
    downside_volatility,
    rsi,
    compute_all,
    zscore,
)


class TestReturns(unittest.TestCase):
    def test_basic(self):
        closes = [100, 105, 110, 108, 112]
        # returns(closes, 2) = closes[-1] / closes[-3] - 1 = 112/110 - 1
        self.assertAlmostEqual(returns(closes, 2), 112 / 110 - 1, places=6)

    def test_insufficient_data(self):
        self.assertIsNone(returns([100, 105], 5))

    def test_full_period(self):
        closes = [100, 110, 120]
        self.assertAlmostEqual(returns(closes, 2), 0.2, places=6)


class TestVolatility(unittest.TestCase):
    def test_constant_price(self):
        closes = [100.0] * 25
        self.assertEqual(volatility(closes, 20), 0)

    def test_insufficient_data(self):
        self.assertIsNone(volatility([100], 20))

    def test_positive(self):
        closes = [100 + i * 0.5 for i in range(25)]
        v = volatility(closes, 20)
        self.assertIsNotNone(v)
        self.assertGreater(v, 0)


class TestVolumeTrend(unittest.TestCase):
    def test_increasing(self):
        volumes = [100 + i * 10 for i in range(15)]
        vt = volume_trend(volumes, 10)
        self.assertIsNotNone(vt)
        self.assertGreater(vt, 0)

    def test_decreasing(self):
        volumes = [200 - i * 10 for i in range(15)]
        vt = volume_trend(volumes, 10)
        self.assertIsNotNone(vt)
        self.assertLess(vt, 0)


class TestMADistance(unittest.TestCase):
    def test_above_ma(self):
        closes = [100] * 19 + [110]
        dist = ma_distance(closes, 20)
        self.assertIsNotNone(dist)
        self.assertGreater(dist, 0)

    def test_below_ma(self):
        closes = [110] * 19 + [100]
        dist = ma_distance(closes, 20)
        self.assertIsNotNone(dist)
        self.assertLess(dist, 0)


class TestBreakoutStrength(unittest.TestCase):
    def test_at_high(self):
        closes = [100, 105, 110, 108, 115]
        highs = [101, 106, 111, 109, 115]
        self.assertAlmostEqual(breakout_strength(closes, highs, 5), 1.0, places=6)

    def test_below_high(self):
        closes = [100, 105, 110, 108, 112]
        highs = [101, 106, 115, 109, 113]
        bo = breakout_strength(closes, highs, 5)
        self.assertLess(bo, 1.0)


class TestRSI(unittest.TestCase):
    def test_all_gains(self):
        closes = [100 + i for i in range(20)]
        self.assertEqual(rsi(closes, 14), 100)

    def test_all_losses(self):
        closes = [120 - i for i in range(20)]
        self.assertEqual(rsi(closes, 14), 0)

    def test_mixed(self):
        closes = [100, 102, 101, 103, 102, 104, 103, 105, 104, 106, 105, 107, 106, 108, 107]
        val = rsi(closes, 14)
        self.assertIsNotNone(val)
        self.assertGreater(val, 50)  # More up than down


class TestZScore(unittest.TestCase):
    def test_basic(self):
        values = {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5}
        result = zscore(values)
        self.assertEqual(len(result), 5)
        # Mean of z-scores should be ~0
        self.assertAlmostEqual(sum(result.values()) / len(result), 0, places=10)

    def test_with_none(self):
        values = {"a": 1, "b": None, "c": 3, "d": 4, "e": 5}
        result = zscore(values)
        self.assertEqual(len(result), 4)
        self.assertNotIn("b", result)


class TestComputeAll(unittest.TestCase):
    def test_normal(self):
        closes = [100 + i * 0.5 for i in range(100)]
        volumes = [1000 + i * 10 for i in range(100)]
        highs = [c + 1 for c in closes]
        result = compute_all(closes, volumes, highs)
        self.assertIn("mom_10d", result)
        self.assertIn("vol20", result)
        self.assertIn("rsi", result)

    def test_insufficient_data(self):
        result = compute_all([100, 101], [1000, 1010], [101, 102])
        self.assertEqual(result, {})


if __name__ == "__main__":
    unittest.main()
