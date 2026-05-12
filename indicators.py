"""技术指标计算模块 - 量价分析、大单估算、筹码分布"""

import pandas as pd
import numpy as np
from config import (
    VOLUME_MA_PERIOD, EMA_SHORT, EMA_LONG,
    MACD_FAST, MACD_SLOW, MACD_SIGNAL,
    OBV_DIVERGENCE_WINDOW, VOLATILITY_PERIOD,
    CHIP_PERIOD, BREAKOUT_WINDOW,
)


def compute_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """一次性计算所有指标，返回带指标列的DataFrame"""
    df = df.copy()
    df = _volume_price_indicators(df)
    df = _large_order_indicators(df)
    df = _chip_distribution_indicators(df)
    df = _trend_indicators(df)
    return df


# ──────────────────────────────────────────────
# A. 量价分析指标
# ──────────────────────────────────────────────

def _volume_price_indicators(df: pd.DataFrame) -> pd.DataFrame:
    # OBV（能量潮）
    obv = [0.0]
    for i in range(1, len(df)):
        if df["close"].iloc[i] > df["close"].iloc[i - 1]:
            obv.append(obv[-1] + df["volume"].iloc[i])
        elif df["close"].iloc[i] < df["close"].iloc[i - 1]:
            obv.append(obv[-1] - df["volume"].iloc[i])
        else:
            obv.append(obv[-1])
    df["obv"] = obv

    # OBV的均线
    df["obv_ma"] = df["obv"].rolling(VOLUME_MA_PERIOD).mean()

    # 量比 = 当日成交量 / N日均量
    df["volume_ma"] = df["volume"].rolling(VOLUME_MA_PERIOD).mean()
    df["volume_ratio"] = df["volume"] / df["volume_ma"].replace(0, np.nan)

    # 量价背离检测：价格创新高但OBV未创新高
    df["price_high_N"] = df["close"].rolling(OBV_DIVERGENCE_WINDOW).max()
    df["obv_high_N"] = df["obv"].rolling(OBV_DIVERGENCE_WINDOW).max()
    # 价格在N日最高附近（98%以上）但OBV低于N日最高
    df["bearish_divergence"] = (
        (df["close"] >= df["price_high_N"] * 0.98) &
        (df["obv"] < df["obv_high_N"] * 0.95)
    )

    # 放量突破：价格突破N日高点 + 量比>阈值
    df["price_breakout_high"] = df["close"].rolling(BREAKOUT_WINDOW).max().shift(1)
    df["volume_breakout"] = (
        (df["close"] > df["price_breakout_high"]) &
        (df["volume_ratio"] > 1.5)
    )

    # 20日波动率
    df["volatility"] = df["close"].pct_change().rolling(VOLATILITY_PERIOD).std()

    return df


# ──────────────────────────────────────────────
# B. 大单估算指标
# ──────────────────────────────────────────────

def _large_order_indicators(df: pd.DataFrame) -> pd.DataFrame:
    # 平均成交价 = amount / volume
    df["avg_trade_price"] = np.where(
        df["volume"] > 0,
        df["amount"] / df["volume"],
        df["close"],
    )

    # 平均成交价相对于收盘价的偏离
    df["avg_price_bias"] = (df["avg_trade_price"] - df["close"]) / df["close"]

    # 异常成交额：当日成交额 / 20日均成交额
    df["amount_ma"] = df["amount"].rolling(VOLUME_MA_PERIOD).mean()
    df["amount_ratio"] = df["amount"] / df["amount_ma"].replace(0, np.nan)

    # 资金流向：(close-low)/(high-low) * amount，估算主动买入占比
    hl_range = (df["high"] - df["low"]).replace(0, np.nan)
    df["buy_power_ratio"] = (df["close"] - df["low"]) / hl_range
    df["buy_amount"] = df["buy_power_ratio"] * df["amount"]
    df["sell_amount"] = (1 - df["buy_power_ratio"]) * df["amount"]
    df["net_buy_amount"] = df["buy_amount"] - df["sell_amount"]

    # 大资金活动信号：成交额>2倍均值
    df["large_order_active"] = df["amount_ratio"] > 2.0

    return df


# ──────────────────────────────────────────────
# C. 筹码分布指标
# ──────────────────────────────────────────────

def _chip_distribution_indicators(df: pd.DataFrame) -> pd.DataFrame:
    # 近N日成交量加权平均成本
    window = CHIP_PERIOD
    vol = df["volume"].values
    close = df["close"].values
    vwap = np.full(len(df), np.nan)
    for i in range(window, len(df)):
        v = vol[i - window:i]
        c = close[i - window:i]
        total_vol = v.sum()
        if total_vol > 0:
            vwap[i] = (v * c).sum() / total_vol
    df["chip_cost"] = vwap

    # 筹码密集区上沿（75%分位成本）和下沿（25%分位成本）
    chip_upper = np.full(len(df), np.nan)
    chip_lower = np.full(len(df), np.nan)
    for i in range(window, len(df)):
        v = vol[i - window:i]
        c = close[i - window:i]
        # 按价格排序后计算分位
        sorted_idx = np.argsort(c)
        cum_vol = np.cumsum(v[sorted_idx])
        total = cum_vol[-1]
        if total > 0:
            cum_pct = cum_vol / total
            idx_25 = np.searchsorted(cum_pct, 0.25)
            idx_75 = np.searchsorted(cum_pct, 0.75)
            chip_lower[i] = c[sorted_idx[min(idx_25, len(c) - 1)]]
            chip_upper[i] = c[sorted_idx[min(idx_75, len(c) - 1)]]
    df["chip_upper"] = chip_upper
    df["chip_lower"] = chip_lower

    # 获利盘比例：当前价格高于历史加权成本的天数占比
    profit_ratio = np.full(len(df), np.nan)
    for i in range(window, len(df)):
        v = vol[i - window:i]
        c = close[i - window:i]
        total_vol = v.sum()
        if total_vol > 0:
            profit_ratio[i] = v[c <= close[i]].sum() / total_vol
    df["profit_ratio"] = profit_ratio

    # 乖离率 = (close - chip_cost) / chip_cost
    df["bias_ratio"] = (df["close"] - df["chip_cost"]) / df["chip_cost"]

    return df


# ──────────────────────────────────────────────
# D. 趋势指标
# ──────────────────────────────────────────────

def _trend_indicators(df: pd.DataFrame) -> pd.DataFrame:
    # EMA
    df["ema_short"] = df["close"].ewm(span=EMA_SHORT, adjust=False).mean()
    df["ema_long"] = df["close"].ewm(span=EMA_LONG, adjust=False).mean()

    # MACD
    ema_fast = df["close"].ewm(span=MACD_FAST, adjust=False).mean()
    ema_slow = df["close"].ewm(span=MACD_SLOW, adjust=False).mean()
    df["macd_dif"] = ema_fast - ema_slow
    df["macd_dea"] = df["macd_dif"].ewm(span=MACD_SIGNAL, adjust=False).mean()
    df["macd_hist"] = (df["macd_dif"] - df["macd_dea"]) * 2

    # EMA金叉/死叉
    df["ema_cross_up"] = (df["ema_short"] > df["ema_long"]) & (df["ema_short"].shift(1) <= df["ema_long"].shift(1))
    df["ema_cross_down"] = (df["ema_short"] < df["ema_long"]) & (df["ema_short"].shift(1) >= df["ema_long"].shift(1))

    # MACD金叉/死叉
    df["macd_cross_up"] = (df["macd_dif"] > df["macd_dea"]) & (df["macd_dif"].shift(1) <= df["macd_dea"].shift(1))
    df["macd_cross_down"] = (df["macd_dif"] < df["macd_dea"]) & (df["macd_dif"].shift(1) >= df["macd_dea"].shift(1))

    # MA20
    df["ma20"] = df["close"].rolling(EMA_SHORT).mean()
    df["ma60"] = df["close"].rolling(EMA_LONG).mean()

    return df
