"""
市场状态检测模块
基于宽度、趋势、波动率三维信号判断牛市/震荡/熊市
"""

import statistics
from typing import Optional


class MarketRegime:
    """市场状态枚举"""
    BULL = "BULL"
    NEUTRAL = "NEUTRAL"
    BEAR = "BEAR"


LABELS = {
    MarketRegime.BULL: "🟢牛市进攻",
    MarketRegime.NEUTRAL: "🟡震荡中性",
    MarketRegime.BEAR: "🔴熊市防守",
}

# 默认检测参数
DEFAULT_THRESHOLDS = {
    "bull_breadth": 0.55,      # 牛市宽度阈值
    "bull_trend": 0.05,        # 牛市趋势阈值
    "bear_breadth": 0.35,      # 熊市宽度阈值
    "bear_trend": -0.05,       # 熊市趋势阈值
    "bear_breadth_floor": 0.30,  # 绝对熊市宽度
    "confirm_days": 3,         # 切换确认天数
    "ma_period": 20,           # 均线周期
    "trend_period": 20,        # 趋势计算周期
}


def calc_breadth(
    stocks: dict,
    date_idx: dict,
    date: str,
    ma_period: int = 20,
) -> float:
    """
    计算市场宽度（20日均线上方个股占比）

    Returns:
        0.0 ~ 1.0
    """
    above = 0
    total = 0
    for key in stocks:
        if date not in date_idx.get(key, {}):
            continue
        idx = date_idx[key][date]
        closes = stocks[key]["close"][: idx + 1]
        if len(closes) < ma_period:
            continue
        ma = sum(closes[-ma_period:]) / ma_period
        if closes[-1] > ma:
            above += 1
        total += 1
    return above / total if total > 0 else 0.5


def calc_trend(
    stocks: dict,
    date_idx: dict,
    date: str,
    period: int = 20,
) -> float:
    """
    计算等权指数N日涨跌幅

    Returns:
        平均收益率
    """
    rets = []
    for key in stocks:
        if date not in date_idx.get(key, {}):
            continue
        idx = date_idx[key][date]
        closes = stocks[key]["close"]
        if idx >= period:
            rets.append(closes[idx] / closes[idx - period] - 1)
    return sum(rets) / len(rets) if rets else 0


def detect(
    stocks: dict,
    date_idx: dict,
    date: str,
    thresholds: Optional[dict] = None,
) -> tuple[str, dict]:
    """
    检测市场状态

    Args:
        stocks: 股票数据
        date_idx: 日期索引
        date: 目标日期
        thresholds: 自定义阈值（可选）

    Returns:
        (regime, metrics)
        regime: "BULL" / "NEUTRAL" / "BEAR"
        metrics: {breadth, trend}
    """
    t = {**DEFAULT_THRESHOLDS, **(thresholds or {})}

    breadth = calc_breadth(stocks, date_idx, date, t["ma_period"])
    trend = calc_trend(stocks, date_idx, date, t["trend_period"])

    if breadth > t["bull_breadth"] and trend > t["bull_trend"]:
        regime = MarketRegime.BULL
    elif breadth < t["bear_breadth"] and trend < t["bear_trend"]:
        regime = MarketRegime.BEAR
    elif breadth < t["bear_breadth_floor"]:
        regime = MarketRegime.BEAR
    else:
        regime = MarketRegime.NEUTRAL

    return regime, {"breadth": breadth, "trend": trend}


class RegimeTracker:
    """
    带滞后确认的状态跟踪器
    避免状态频繁切换（whipsaw）
    """

    def __init__(self, confirm_days: int = 3):
        self.confirm_days = confirm_days
        self.current = MarketRegime.NEUTRAL
        self._pending = None
        self._pending_count = 0
        self.history: list[tuple[str, str, dict]] = []

    def update(
        self, stocks: dict, date_idx: dict, date: str, thresholds: Optional[dict] = None
    ) -> str:
        """
        更新状态（每日调用）

        Returns:
            当前状态
        """
        regime, metrics = detect(stocks, date_idx, date, thresholds)

        if regime != self.current:
            if self._pending == regime:
                self._pending_count += 1
            else:
                self._pending = regime
                self._pending_count = 1

            if self._pending_count >= self.confirm_days:
                self.current = regime
                self._pending = None
                self._pending_count = 0
                self.history.append((date, regime, metrics))
        else:
            self._pending = None
            self._pending_count = 0

        return self.current
