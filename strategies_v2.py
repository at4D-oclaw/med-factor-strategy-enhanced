"""交易策略 V2 - 优化版：放宽入场、移动止盈、灵活匹配"""

import pandas as pd
import numpy as np


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(period, min_periods=period).mean()
    avg_loss = loss.rolling(period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def compute_all_indicators_v2(df: pd.DataFrame, params: dict) -> pd.DataFrame:
    """V2 指标计算，接受参数化"""
    df = df.copy()
    ema_s = params.get("ema_short", 10)
    ema_l = params.get("ema_long", 30)
    rsi_p = params.get("rsi_period", 14)
    vol_ma = params.get("volume_ma_period", 20)
    chip_p = params.get("chip_period", 60)
    breakout_w = params.get("breakout_window", 40)

    # EMA
    df["ema_short"] = df["close"].ewm(span=ema_s, adjust=False).mean()
    df["ema_long"] = df["close"].ewm(span=ema_l, adjust=False).mean()
    df["ema_mid"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ma20"] = df["close"].rolling(20).mean()

    # MACD
    ema12 = df["close"].ewm(span=12, adjust=False).mean()
    ema26 = df["close"].ewm(span=26, adjust=False).mean()
    df["macd_dif"] = ema12 - ema26
    df["macd_dea"] = df["macd_dif"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = (df["macd_dif"] - df["macd_dea"]) * 2

    # RSI
    df["rsi"] = compute_rsi(df["close"], rsi_p)

    # EMA交叉
    df["ema_cross_up"] = (df["ema_short"] > df["ema_long"]) & (df["ema_short"].shift(1) <= df["ema_long"].shift(1))
    df["ema_cross_down"] = (df["ema_short"] < df["ema_long"]) & (df["ema_short"].shift(1) >= df["ema_long"].shift(1))

    # MACD交叉
    df["macd_cross_up"] = (df["macd_dif"] > df["macd_dea"]) & (df["macd_dif"].shift(1) <= df["macd_dea"].shift(1))

    # 量比
    df["volume_ma"] = df["volume"].rolling(vol_ma).mean()
    df["volume_ratio"] = df["volume"] / df["volume_ma"].replace(0, np.nan)

    # 波动率
    df["volatility"] = df["close"].pct_change().rolling(vol_ma).std()

    # OBV
    obv = [0.0]
    for i in range(1, len(df)):
        if df["close"].iloc[i] > df["close"].iloc[i - 1]:
            obv.append(obv[-1] + df["volume"].iloc[i])
        elif df["close"].iloc[i] < df["close"].iloc[i - 1]:
            obv.append(obv[-1] - df["volume"].iloc[i])
        else:
            obv.append(obv[-1])
    df["obv"] = obv
    df["obv_ma"] = df["obv"].rolling(vol_ma).mean()

    # 量价背离
    df["price_high_N"] = df["close"].rolling(20).max()
    df["obv_high_N"] = df["obv"].rolling(20).max()
    df["bearish_divergence"] = (
        (df["close"] >= df["price_high_N"] * 0.98) &
        (df["obv"] < df["obv_high_N"] * 0.90)  # 放宽到90%（原95%）
    )

    # 放量突破
    df["price_breakout_high"] = df["close"].rolling(breakout_window := breakout_w).max().shift(1)
    df["volume_breakout"] = (
        (df["close"] > df["price_breakout_high"]) &
        (df["volume_ratio"] > 1.2)
    )

    # 大单估算
    df["amount_ma"] = df["amount"].rolling(vol_ma).mean()
    df["amount_ratio"] = df["amount"] / df["amount_ma"].replace(0, np.nan)
    hl_range = (df["high"] - df["low"]).replace(0, np.nan)
    df["buy_power_ratio"] = (df["close"] - df["low"]) / hl_range
    df["net_buy_amount"] = (2 * df["buy_power_ratio"] - 1) * df["amount"]
    df["large_order_active"] = df["amount_ratio"] > 2.0

    # 筹码
    window = chip_p
    vol = df["volume"].values
    close = df["close"].values
    vwap = np.full(len(df), np.nan)
    chip_upper = np.full(len(df), np.nan)
    for i in range(window, len(df)):
        v = vol[i - window:i]
        c = close[i - window:i]
        total = v.sum()
        if total > 0:
            vwap[i] = (v * c).sum() / total
            sorted_idx = np.argsort(c)
            cum_vol = np.cumsum(v[sorted_idx])
            cum_pct = cum_vol / cum_vol[-1]
            idx_75 = np.searchsorted(cum_pct, 0.75)
            chip_upper[i] = c[sorted_idx[min(idx_75, len(c) - 1)]]
    df["chip_cost"] = vwap
    df["chip_upper"] = chip_upper
    df["bias_ratio"] = (df["close"] - df["chip_cost"]) / df["chip_cost"]

    # 最高价追踪（用于移动止盈）
    df["recent_high"] = df["high"].rolling(10).max()

    return df


def match_strategy_v2(df: pd.DataFrame, params: dict) -> str:
    """V2 策略匹配 - 基于更长周期的综合判断"""
    lookback = params.get("strategy_lookback", 120)
    if len(df) < lookback:
        return "trend"

    recent = df.tail(lookback)
    vol_mean = recent["volatility"].mean()

    # 趋势强度：EMA短>长的比例
    ema_above_ratio = (recent["ema_short"] > recent["ema_long"]).mean()

    # 大资金活动频率
    large_order_freq = recent["large_order_active"].mean()

    if vol_mean < params.get("sideways_vol_threshold", 0.06) and large_order_freq > 0.05:
        return "accumulation"

    if ema_above_ratio > 0.55:
        return "trend"

    if "chip_upper" in recent.columns and recent["chip_upper"].notna().any():
        last_close = recent["close"].iloc[-1]
        chip_up = recent["chip_upper"].iloc[-1]
        if not np.isnan(chip_up) and abs(last_close - chip_up) / chip_up < 0.15:
            return "chip"

    # 默认：看整体趋势
    if ema_above_ratio > 0.4:
        return "trend"
    return "accumulation"


def generate_signals_v2(df: pd.DataFrame, strategy: str, params: dict) -> pd.DataFrame:
    """V2 信号生成"""
    df = df.copy()
    df["signal"] = ""
    df["signal_price"] = 0.0
    df["signal_reason"] = ""

    if strategy == "accumulation":
        df = _strategy_accumulation_v2(df, params)
    elif strategy == "chip":
        df = _strategy_chip_v2(df, params)
    else:
        df = _strategy_trend_v2(df, params)

    return df


def _trailing_stop_check(price: float, entry_price: float, highest_since_entry: float,
                         params: dict) -> tuple[bool, str]:
    """移动止盈检查"""
    trigger = params.get("trailing_trigger", 0.10)
    trail_pct = params.get("trailing_pct", 0.05)
    stop_loss = params.get("stop_loss", 0.08)

    # 固定止损
    if price < entry_price * (1 - stop_loss):
        return True, f"止损({stop_loss*100:.0f}%)"

    # 移动止盈：盈利超过trigger后，从最高点回撤trail_pct则止盈
    if highest_since_entry > entry_price * (1 + trigger):
        trail_stop = highest_since_entry * (1 - trail_pct)
        if price < trail_stop:
            profit_pct = (highest_since_entry / entry_price - 1) * 100
            return True, f"移动止盈(峰值+{profit_pct:.0f}%,回撤{trail_pct*100:.0f}%)"

    return False, ""


# ──────────────────────────────────────────────
# 策略A V2: 机构吸筹突破
# ──────────────────────────────────────────────

def _strategy_accumulation_v2(df: pd.DataFrame, params: dict) -> pd.DataFrame:
    in_position = False
    add_count = 0
    entry_price = 0.0
    highest = 0.0
    start_idx = max(params.get("breakout_window", 40), 30)

    for i in range(start_idx, len(df)):
        row = df.iloc[i]
        price = row["close"]

        if not in_position:
            # 入场条件1：放量突破
            cond1 = row.get("volume_breakout", False)
            # 入场条件2：RSI从超卖回升 + MACD金叉
            cond2 = (row.get("rsi", 50) < params.get("rsi_oversold", 35) + 10 and
                     row.get("macd_cross_up", False))
            # 入场条件3：大单异常放量 + 价格站上EMA短期
            cond3 = (row.get("amount_ratio", 1) > 2.0 and
                     price > row.get("ema_short", price))

            if cond1 or cond2 or cond3:
                df.iloc[i, df.columns.get_loc("signal")] = "buy_open"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "吸筹突破入场"
                in_position = True
                add_count = 0
                entry_price = price
                highest = price
        else:
            highest = max(highest, price)
            stopped, reason = _trailing_stop_check(price, entry_price, highest, params)
            if stopped:
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = reason
                in_position = False
                continue

            # 加仓：缩量回踩EMA短期均线
            if add_count < params.get("max_add_times", 2):
                ema_s = row.get("ema_short", price)
                if (row.get("volume_ratio", 1) < 0.8 and
                        abs(price - ema_s) / ema_s < 0.03 and
                        price > entry_price):
                    df.iloc[i, df.columns.get_loc("signal")] = "buy_add"
                    df.iloc[i, df.columns.get_loc("signal_price")] = price
                    df.iloc[i, df.columns.get_loc("signal_reason")] = "回踩均线加仓"
                    add_count += 1

            # 减仓：RSI超买或量价背离
            if row.get("rsi", 50) > params.get("rsi_overbought", 70):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_reduce"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = f"RSI超买({row['rsi']:.0f})"

            # 平仓：跌破EMA长期
            if price < row.get("ema_long", price) and row.get("volume_ratio", 1) > 1.2:
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "跌破长期均线"
                in_position = False

    return df


# ──────────────────────────────────────────────
# 策略B V2: 趋势跟随
# ──────────────────────────────────────────────

def _strategy_trend_v2(df: pd.DataFrame, params: dict) -> pd.DataFrame:
    in_position = False
    add_count = 0
    entry_price = 0.0
    highest = 0.0
    pullback = params.get("pullback_pct", 0.05)
    start_idx = params.get("ema_long", 30)

    for i in range(start_idx, len(df)):
        row = df.iloc[i]
        price = row["close"]
        ema_s = row.get("ema_short", price)
        ema_l = row.get("ema_long", price)

        if not in_position:
            # 入场条件1：EMA金叉 + 价格在EMA短期上方
            cond1 = row.get("ema_cross_up", False) and price > ema_s * 0.97
            # 入场条件2：EMA多头排列 + 回调到EMA短期附近
            cond2 = (ema_s > ema_l and
                     abs(price - ema_s) / ema_s < pullback and
                     row.get("macd_dif", 0) > row.get("macd_dea", 0))
            # 入场条件3：MACD金叉 + RSI从超卖回升
            cond3 = (row.get("macd_cross_up", False) and
                     row.get("rsi", 50) < 45 and
                     price > ema_l)

            if cond1 or cond2 or cond3:
                df.iloc[i, df.columns.get_loc("signal")] = "buy_open"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "趋势入场"
                in_position = True
                add_count = 0
                entry_price = price
                highest = price
        else:
            highest = max(highest, price)
            stopped, reason = _trailing_stop_check(price, entry_price, highest, params)
            if stopped:
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = reason
                in_position = False
                continue

            # 加仓：创新高 + 缩量回调
            if add_count < params.get("max_add_times", 2):
                if (price > entry_price and
                    row.get("volume_ratio", 1) < 1.0 and
                    abs(price - ema_s) / ema_s < pullback):
                    df.iloc[i, df.columns.get_loc("signal")] = "buy_add"
                    df.iloc[i, df.columns.get_loc("signal_price")] = price
                    df.iloc[i, df.columns.get_loc("signal_reason")] = "趋势回调加仓"
                    add_count += 1

            # 减仓：RSI超买
            if row.get("rsi", 50) > params.get("rsi_overbought", 70):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_reduce"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = f"RSI超买({row['rsi']:.0f})"

            # 平仓：EMA死叉
            if row.get("ema_cross_down", False):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "EMA死叉平仓"
                in_position = False

    return df


# ──────────────────────────────────────────────
# 策略C V2: 筹码突破
# ──────────────────────────────────────────────

def _strategy_chip_v2(df: pd.DataFrame, params: dict) -> pd.DataFrame:
    in_position = False
    add_count = 0
    entry_price = 0.0
    highest = 0.0
    vol_thresh = params.get("volume_ratio_threshold", 1.2)
    start_idx = params.get("chip_period", 60)

    for i in range(start_idx, len(df)):
        row = df.iloc[i]
        price = row["close"]
        chip_up = row.get("chip_upper", np.nan)

        if np.isnan(chip_up):
            continue

        if not in_position:
            # 入场条件1：突破筹码上沿 + 放量
            cond1 = (price > chip_up and
                     row.get("volume_ratio", 1) > vol_thresh and
                     df["close"].iloc[i - 1] <= chip_up * 1.02)
            # 入场条件2：站稳筹码上沿（连续2天在上方）
            cond2 = (i >= 2 and
                     price > chip_up and
                     df["close"].iloc[i - 1] > chip_up and
                     df["close"].iloc[i - 2] <= chip_up * 1.02)

            if cond1 or cond2:
                df.iloc[i, df.columns.get_loc("signal")] = "buy_open"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "筹码突破入场"
                in_position = True
                add_count = 0
                entry_price = price
                highest = price
        else:
            highest = max(highest, price)
            stopped, reason = _trailing_stop_check(price, entry_price, highest, params)
            if stopped:
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = reason
                in_position = False
                continue

            # 加仓：回踩筹码上沿确认支撑
            if add_count < params.get("max_add_times", 2):
                if (abs(price - chip_up) / chip_up < 0.03 and
                    row.get("volume_ratio", 1) < 1.0 and
                    price > entry_price):
                    df.iloc[i, df.columns.get_loc("signal")] = "buy_add"
                    df.iloc[i, df.columns.get_loc("signal_price")] = price
                    df.iloc[i, df.columns.get_loc("signal_reason")] = "回踩筹码加仓"
                    add_count += 1

            # 减仓：乖离率过大
            bias = row.get("bias_ratio", 0)
            if bias > params.get("bias_threshold", 0.20):
                df.iloc[i, df.columns.get_loc("signal")] = "sell_reduce"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = f"乖离率过大({bias:.1%})"

            # 平仓：跌破筹码上沿
            if price < chip_up and df["close"].iloc[i - 1] >= chip_up:
                df.iloc[i, df.columns.get_loc("signal")] = "sell_close"
                df.iloc[i, df.columns.get_loc("signal_price")] = price
                df.iloc[i, df.columns.get_loc("signal_reason")] = "跌破筹码上沿"
                in_position = False

    return df
