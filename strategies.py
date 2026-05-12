"""交易策略核心逻辑 - 信号生成"""

import pandas as pd
import numpy as np
from config import (
    SIDEWAYS_VOL_THRESHOLD, VOLUME_RATIO_THRESHOLD,
    BIAS_THRESHOLD, POSITION_OPEN, POSITION_ADD, POSITION_MAX,
    MAX_ADD_TIMES, STOP_LOSS_PCT, BREAKOUT_WINDOW, CHIP_PERIOD,
    EMA_LONG,
)


def match_strategy(df: pd.DataFrame) -> str:
    """根据股票特征匹配最合适的策略"""
    if len(df) < 60:
        return "trend"

    recent = df.tail(60)
    vol_mean = recent["volatility"].mean()

    # 低波动 + 偶尔异常放量 → 机构吸筹
    if vol_mean < SIDEWAYS_VOL_THRESHOLD:
        large_order_days = recent["large_order_active"].sum()
        if large_order_days >= 3:
            return "accumulation"

    # 趋势明显 → 趋势跟随
    ema_short_above = (recent["ema_short"] > recent["ema_long"]).sum()
    if ema_short_above > 40:
        return "trend"

    # 价格在筹码密集区附近 → 筹码突破
    if "chip_upper" in recent.columns and recent["chip_upper"].notna().any():
        last_close = recent["close"].iloc[-1]
        chip_up = recent["chip_upper"].iloc[-1]
        if not np.isnan(chip_up) and abs(last_close - chip_up) / chip_up < 0.1:
            return "chip"

    return "trend"


def generate_signals(df: pd.DataFrame, strategy: str) -> pd.DataFrame:
    """根据策略生成交易信号列"""
    df = df.copy()
    df["signal"] = ""       # buy_open, buy_add, sell_reduce, sell_close
    df["signal_price"] = 0.0
    df["signal_reason"] = ""

    if strategy == "accumulation":
        df = _strategy_accumulation(df)
    elif strategy == "chip":
        df = _strategy_chip(df)
    else:
        df = _strategy_trend(df)

    return df


# ──────────────────────────────────────────────
# 策略A: 机构吸筹突破
# ──────────────────────────────────────────────

def _strategy_accumulation(df: pd.DataFrame) -> pd.DataFrame:
    in_position = False
    add_count = 0
    entry_price = 0.0

    for i in range(BREAKOUT_WINDOW, len(df)):
        row = df.iloc[i]
        price = row["close"]

        if not in_position:
            # 建仓条件：放量突破 + 之前有缩量横盘
            if row.get("volume_breakout", False):
                recent_vol = df["volatility"].iloc[max(0, i - 20):i].mean()
                if recent_vol < SIDEWAYS_VOL_THRESHOLD * 1.5:
                    df.iloc[i, df.columns.get_loc("signal")] = "buy_open"
                    df.iloc[i, df.columns.get_loc("signal_price")] = price
                    df.iloc[i, df.columns.get_loc("signal_reason")] = "放量突破横盘区间"
                    in_position = True
                    add_count = 0
                    entry_price = price
        else:
            # 止损
            if price < entry_price * (1 - STOP_LOSS_PCT):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = f"止损({STOP_LOSS_PCT*100:.0f}%)"
                in_position = False
                continue

            # 加仓：缩量回踩不破支撑
            if add_count < MAX_ADD_TIMES:
                if (row.get("volume_ratio", 1) < 0.8 and
                        price > row.get("ma20", price) and
                        row.get("bias_ratio", 0) < 0.05):
                    df.iloc[i, df.columns.get_loc("signal")] = "buy_add"
                    df.iloc[i, df.columns.get_loc("signal_price")] = price
                    df.iloc[i, df.columns.get_loc("signal_reason")] = "缩量回踩支撑"
                    add_count += 1

            # 减仓：量价背离
            if row.get("bearish_divergence", False):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_reduce"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "量价背离"

            # 平仓：跌破MA20 + 放量
            if price < row.get("ma20", price) and row.get("volume_ratio", 1) > 1.5:
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "跌破MA20放量"
                in_position = False

    return df


# ──────────────────────────────────────────────
# 策略B: 趋势跟随
# ──────────────────────────────────────────────

def _strategy_trend(df: pd.DataFrame) -> pd.DataFrame:
    in_position = False
    add_count = 0
    entry_price = 0.0

    for i in range(EMA_LONG, len(df)):
        row = df.iloc[i]
        price = row["close"]

        if not in_position:
            # 建仓：EMA金叉 + MACD金叉 + 回调到EMA20附近
            if (row.get("ema_cross_up", False) or
                (row.get("ema_short", 0) > row.get("ema_long", 0))):
                # 检查是否回调到EMA20附近
                ema20 = row.get("ema_short", price)
                if abs(price - ema20) / ema20 < 0.03:
                    if row.get("macd_dif", 0) > row.get("macd_dea", 0):
                        df.iloc[i, df.columns.get_loc("signal")] = "buy_open"
                        df.iloc[i, df.columns.get_loc("signal_price")] = price
                        df.iloc[i, df.columns.get_loc("signal_reason")] = "趋势确认回调建仓"
                        in_position = True
                        add_count = 0
                        entry_price = price
        else:
            # 止损
            if price < entry_price * (1 - STOP_LOSS_PCT):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = f"止损({STOP_LOSS_PCT*100:.0f}%)"
                in_position = False
                continue

            # 加仓：回调到EMA20不破
            if add_count < MAX_ADD_TIMES:
                ema20 = row.get("ema_short", price)
                if (price > ema20 and
                    abs(price - ema20) / ema20 < 0.03 and
                    row.get("volume_ratio", 1) < 1.0):
                    df.iloc[i, df.columns.get_loc("signal")] = "buy_add"
                    df.iloc[i, df.columns.get_loc("signal_price")] = price
                    df.iloc[i, df.columns.get_loc("signal_reason")] = "趋势回调加仓"
                    add_count += 1

            # 减仓：MACD顶背离
            if row.get("bearish_divergence", False):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_reduce"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "MACD顶背离"

            # 平仓：EMA死叉或跌破EMA60
            if row.get("ema_cross_down", False) or price < row.get("ema_long", price):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "趋势反转平仓"
                in_position = False

    return df


# ──────────────────────────────────────────────
# 策略C: 筹码突破
# ──────────────────────────────────────────────

def _strategy_chip(df: pd.DataFrame) -> pd.DataFrame:
    in_position = False
    add_count = 0
    entry_price = 0.0

    for i in range(CHIP_PERIOD, len(df)):
        row = df.iloc[i]
        price = row["close"]
        chip_up = row.get("chip_upper", np.nan)

        if np.isnan(chip_up):
            continue

        if not in_position:
            # 建仓：放量突破筹码密集区上沿
            if (price > chip_up and
                row.get("volume_ratio", 1) > VOLUME_RATIO_THRESHOLD and
                df["close"].iloc[i - 1] <= chip_up):
                df.iloc[i, df.columns.get_loc("signal")] = "buy_open"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "放量突破筹码密集区"
                in_position = True
                add_count = 0
                entry_price = price
        else:
            # 止损
            if price < entry_price * (1 - STOP_LOSS_PCT):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = f"止损({STOP_LOSS_PCT*100:.0f}%)"
                in_position = False
                continue

            # 加仓：回踩筹码上沿确认支撑
            if add_count < MAX_ADD_TIMES:
                if (abs(price - chip_up) / chip_up < 0.03 and
                    row.get("volume_ratio", 1) < 1.0):
                    df.iloc[i, df.columns.get_loc("signal")] = "buy_add"
                    df.iloc[i, df.columns.get_loc("signal_price")] = price
                    df.iloc[i, df.columns.get_loc("signal_reason")] = "回踩筹码支撑加仓"
                    add_count += 1

            # 减仓：远离筹码密集区
            bias = row.get("bias_ratio", 0)
            if bias > BIAS_THRESHOLD:
                df.iloc[i, df.columns.get_loc("signal")] = "sell_reduce"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = f"乖离率过大({bias:.1%})"

            # 平仓：跌破筹码上沿
            if price < chip_up and df["close"].iloc[i - 1] >= chip_up:
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "跌破筹码密集区上沿"
                in_position = False

    return df
