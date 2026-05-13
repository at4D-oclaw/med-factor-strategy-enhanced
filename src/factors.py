"""
因子计算库
提供动量、波动率、趋势、技术指标等量化因子（含增强因子）
"""

import math
import statistics
from typing import Optional, Dict, List
from .factors_enhanced import create_enhanced_factors
from .data_router import get_data_router


def returns(closes: list[float], days: int) -> Optional[float]:
    """N日累计收益率"""
    if len(closes) < days + 1:
        return None
    return (closes[-1] / closes[-days - 1]) - 1


def volatility(closes: list[float], days: int = 20) -> Optional[float]:
    """年化波动率"""
    if len(closes) < days + 1:
        return None
    rets = [(closes[i] / closes[i - 1]) - 1 for i in range(-days, 0)]
    return statistics.stdev(rets) * math.sqrt(252) if len(rets) > 1 else 0


def volume_trend(volumes: list[float], days: int = 10) -> Optional[float]:
    """成交量线性回归斜率 / 均值（归一化趋势）"""
    if len(volumes) < days:
        return None
    recent = volumes[-days:]
    x = list(range(days))
    mx, my = sum(x) / days, sum(recent) / days
    cov = sum((x[i] - mx) * (recent[i] - my) for i in range(days))
    var = sum((x[i] - mx) ** 2 for i in range(days))
    slope = cov / var if var > 0 else 0
    return slope / my if my > 0 else None


def ma_distance(closes: list[float], period: int = 20) -> Optional[float]:
    """收盘价相对N日均线偏离度"""
    if len(closes) < period:
        return None
    ma = sum(closes[-period:]) / period
    return (closes[-1] / ma) - 1


def breakout_strength(
    closes: list[float], highs: list[float], days: int = 20
) -> Optional[float]:
    """突破强度 = 当前价 / N日最高价"""
    if len(closes) < days:
        return None
    high_n = max(highs[-days:])
    return closes[-1] / high_n if high_n > 0 else 0


def trend_consistency(closes: list[float], days: int = 40) -> Optional[float]:
    """趋势一致性 = N日中上涨天数占比"""
    if len(closes) < days + 1:
        return None
    up_days = sum(1 for i in range(-days, 0) if closes[i] > closes[i - 1])
    return up_days / days


def downside_volatility(closes: list[float], days: int = 20) -> Optional[float]:
    """下行波动率（仅计算下跌日的标准差）"""
    if len(closes) < days + 1:
        return None
    rets = [(closes[i] / closes[i - 1]) - 1 for i in range(-days, 0)]
    down_rets = [r for r in rets if r < 0]
    return statistics.stdev(down_rets) * math.sqrt(252) if len(down_rets) > 1 else 0


def rsi(closes: list[float], period: int = 14) -> Optional[float]:
    """RSI 相对强弱指标"""
    if len(closes) < period + 1:
        return None
    gains = [max(closes[i] - closes[i - 1], 0) for i in range(-period, 0)]
    losses = [max(closes[i - 1] - closes[i], 0) for i in range(-period, 0)]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


# ---------- 基础因子计算入口 ----------
BASE_FACTOR_FUNCS = {
    "mom_10d": lambda c, v, h: returns(c, 10),
    "mom_20d": lambda c, v, h: returns(c, 20),
    "mom_40d": lambda c, v, h: returns(c, 40),
    "mom_60d": lambda c, v, h: returns(c, 60),
    "rev_5d": lambda c, v, h: returns(c, 5),
    "vol20": lambda c, v, h: volatility(c, 20),
    "vol60": lambda c, v, h: volatility(c, 60),
    "vt": lambda c, v, h: volume_trend(v, 10),
    "ma5": lambda c, v, h: ma_distance(c, 5),
    "ma20": lambda c, v, h: ma_distance(c, 20),
    "ma60": lambda c, v, h: ma_distance(c, 60),
    "bo": lambda c, v, h: breakout_strength(c, h, 20),
    "tc": lambda c, v, h: trend_consistency(c, 40),
    "dv": lambda c, v, h: downside_volatility(c, 20),
    "rsi": lambda c, v, h: rsi(c, 14),
}

# ---------- 增强因子实例 ----------
ENHANCED_FACTORS = create_enhanced_factors()

# ---------- 完整因子集合 ----------
ALL_FACTOR_FUNCS = {**BASE_FACTOR_FUNCS} volatility(c, 20),
    "vol60": lambda c, v, h: volatility(c, 60),
    "vt": lambda c, v, h: volume_trend(v, 10),
    "ma5": lambda c, v, h: ma_distance(c, 5),
    "ma20": lambda c, v, h: ma_distance(c, 20),
    "ma60": lambda c, v, h: ma_distance(c, 60),
    "bo": lambda c, v, h: breakout_strength(c, h, 20),
    "tc": lambda c, v, h: trend_consistency(c, 40),
    "dv": lambda c, v, h: downside_volatility(c, 20),
    "rsi": lambda c, v, h: rsi(c, 14),
}


def compute_all_base(
    closes: list[float], volumes: list[float], highs: list[float]
) -> dict[str, Optional[float]]:
    """计算基础因子（原med-factor逻辑）"""
    if len(closes) < 60:
        return {}
    return {name: fn(closes, volumes, highs) for name, fn in BASE_FACTOR_FUNCS.items()}


def compute_all_enhanced(symbols: list[str]) -> dict[str, dict[str, float]]:
    """计算增强因子（按股票）"""
    results = {}
    router = get_data_router()
    top20_symbols = router.get_top20_symbols()

    for symbol in symbols:
        symbol_factors = {}
        for factor in ENHANCED_FACTORS:
            try:
                value = factor.calculate(symbol)
                symbol_factors[factor.name] = value
            except Exception as e:
                symbol_factors[factor.name] = 0.0
                print(f"增强因子计算失败({symbol}): {e}")

        # 非Top20股票增强因子设为0
        if symbol not in top20_symbols:
            for factor in ENHANCED_FACTORS:
                symbol_factors[factor.name] = 0.0

        results[symbol] = symbol_factors

    return results


def compute_all_comprehensive(
    closes_dict: dict[str, list[float]],
    volumes_dict: dict[str, list[float]],
    highs_dict: dict[str, list[float]]
) -> dict[str, dict[str, float]]:
    """计算完整因子体系（兼容原接口）"""
    results = {}

    for symbol in closes_dict.keys():
        # 计算基础因子
        base_factors = compute_all_base(
            closes_dict[symbol],
            volumes_dict[symbol],
            highs_dict[symbol]
        )

        # 计算增强因子
        enhanced_factors = compute_all_enhanced([symbol])

        # 合并结果
        symbol_results = base_factors.copy()
        symbol_results.update(enhanced_factors[symbol])

        results[symbol] = symbol_results

    return results


def zscore(values: dict[str, Optional[float]]) -> dict[str, float]:
    """Z-score 标准化（剔除空值）"""
    valid = {k: v for k, v in values.items() if v is not None}
    if len(valid) < 3:
        return {}
    vs = list(valid.values())
    mean = sum(vs) / len(vs)
    std = statistics.stdev(vs) if len(vs) > 1 else 1
    if std == 0:
        std = 1
    return {k: (v - mean) / std for k, v in valid.items()}
