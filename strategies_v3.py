"""交易策略 V3 - 评分制入场 + 移动止盈"""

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


def compute_indicators(df: pd.DataFrame, p: dict) -> pd.DataFrame:
    """计算所有指标"""
    df = df.copy()
    es = p.get("ema_short", 10)
    el = p.get("ema_long", 30)

    df["ema_s"] = df["close"].ewm(span=es, adjust=False).mean()
    df["ema_l"] = df["close"].ewm(span=el, adjust=False).mean()
    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ma20"] = df["close"].rolling(20).mean()
    df["ma60"] = df["close"].rolling(60).mean()

    # MACD
    e12 = df["close"].ewm(span=12, adjust=False).mean()
    e26 = df["close"].ewm(span=26, adjust=False).mean()
    df["dif"] = e12 - e26
    df["dea"] = df["dif"].ewm(span=9, adjust=False).mean()
    df["macd"] = (df["dif"] - df["dea"]) * 2

    # RSI
    df["rsi"] = compute_rsi(df["close"], p.get("rsi_period", 14))

    # 量比
    vol_ma = df["volume"].rolling(20).mean()
    df["vol_ratio"] = df["volume"] / vol_ma.replace(0, np.nan)

    # 成交额比
    amt_ma = df["amount"].rolling(20).mean()
    df["amt_ratio"] = df["amount"] / amt_ma.replace(0, np.nan)

    # 波动率
    df["volatility"] = df["close"].pct_change().rolling(20).std()

    # OBV
    obv = np.zeros(len(df))
    for i in range(1, len(df)):
        if df["close"].iat[i] > df["close"].iat[i-1]:
            obv[i] = obv[i-1] + df["volume"].iat[i]
        elif df["close"].iat[i] < df["close"].iat[i-1]:
            obv[i] = obv[i-1] - df["volume"].iat[i]
        else:
            obv[i] = obv[i-1]
    df["obv"] = obv
    df["obv_ma"] = pd.Series(obv).rolling(20).mean().values

    # 筹码成本
    chip_p = p.get("chip_period", 60)
    vwap = np.full(len(df), np.nan)
    vol_arr = df["volume"].values
    close_arr = df["close"].values
    for i in range(chip_p, len(df)):
        v = vol_arr[i-chip_p:i]
        c = close_arr[i-chip_p:i]
        s = v.sum()
        if s > 0:
            vwap[i] = (v * c).sum() / s
    df["chip_cost"] = vwap
    df["bias"] = (df["close"] - df["chip_cost"]) / df["chip_cost"]

    # N日新高/新低
    df["high_N"] = df["close"].rolling(20).max()
    df["low_N"] = df["close"].rolling(20).min()

    return df


def score_entry(row: pd.Series, prev_row: pd.Series, p: dict) -> tuple[float, str]:
    """入场评分：每个信号加分，返回(分数, 原因)"""
    score = 0.0
    reasons = []

    # 1. 趋势过滤：EMA多头排列（+1）
    if row.get("ema_s", 0) > row.get("ema_l", 0):
        score += 1.0
        reasons.append("EMA多头")

    # 2. 价格在长期均线上方（+1）
    if row["close"] > row.get("ma60", row["close"]):
        score += 1.0
        reasons.append("站上MA60")

    # 3. MACD金叉或DIF>DEA（+1）
    if row.get("dif", 0) > row.get("dea", 0):
        score += 1.0
        reasons.append("MACD多头")
    if row.get("dif", 0) > row.get("dea", 0) and prev_row.get("dif", 0) <= prev_row.get("dea", 0):
        score += 0.5  # 金叉额外加分
        reasons.append("MACD金叉")

    # 4. RSI从超卖区回升（+1.5）
    rsi = row.get("rsi", 50)
    prev_rsi = prev_row.get("rsi", 50)
    if rsi > 30 and prev_rsi <= 30:
        score += 1.5
        reasons.append("RSI超卖回升")
    elif 30 < rsi < 45:
        score += 0.5
        reasons.append("RSI偏低")

    # 5. 放量（+1）
    vr = row.get("vol_ratio", 1)
    if vr > 1.5:
        score += 1.0
        reasons.append("放量")
    elif vr > 1.2:
        score += 0.5
        reasons.append("温和放量")

    # 6. 大单异常（+1）
    if row.get("amt_ratio", 1) > 2.0:
        score += 1.0
        reasons.append("大单活跃")

    # 7. OBV上升趋势（+0.5）
    if row.get("obv", 0) > row.get("obv_ma", 0):
        score += 0.5
        reasons.append("OBV上升")

    # 8. 回调到均线附近（+1）— 趋势中的回调买点
    ema_s = row.get("ema_s", row["close"])
    dist = abs(row["close"] - ema_s) / ema_s if ema_s > 0 else 1
    if dist < 0.03 and row["close"] > row.get("ema_l", 0):
        score += 1.0
        reasons.append("回踩均线")

    # 9. 突破N日新高（+1）
    if row["close"] >= row.get("high_N", row["close"]) * 0.99:
        score += 1.0
        reasons.append("突破新高")

    # 10. 筹码突破（+1）
    chip = row.get("chip_cost", np.nan)
    if not np.isnan(chip) and row["close"] > chip * 1.02:
        score += 0.5
        reasons.append("站上筹码成本")

    return score, "+".join(reasons[:3])


def generate_signals_v3(df: pd.DataFrame, p: dict) -> pd.DataFrame:
    """V3 评分制信号生成"""
    df = df.copy()
    df["signal"] = ""
    df["signal_price"] = 0.0
    df["signal_reason"] = ""

    entry_threshold = p.get("entry_threshold", 3.0)
    stop_loss = p.get("stop_loss", 0.08)
    trail_trigger = p.get("trailing_trigger", 0.10)
    trail_pct = p.get("trailing_pct", 0.05)
    max_add = p.get("max_add_times", 2)

    in_position = False
    add_count = 0
    entry_price = 0.0
    highest = 0.0
    cooldown = 0  # 平仓后冷却期
    reduce_done = False  # 本轮是否已减仓

    start = max(60, p.get("ema_long", 30))

    for i in range(start, len(df)):
        row = df.iloc[i]
        prev = df.iloc[i - 1]
        price = row["close"]

        # 冷却期
        if cooldown > 0:
            cooldown -= 1
            continue

        if not in_position:
            score, reason = score_entry(row, prev, p)
            if score >= entry_threshold:
                df.iat[i, df.columns.get_loc("signal")] = "buy_open"
                df.iat[i, df.columns.get_loc("signal_price")] = price
                df.iat[i, df.columns.get_loc("signal_reason")] = f"[{score:.1f}]{reason}"
                in_position = True
                add_count = 0
                entry_price = price
                highest = price
                reduce_done = False
        else:
            highest = max(highest, price)

            # 止损
            if price < entry_price * (1 - stop_loss):
                df.iat[i, df.columns.get_loc("signal")] = "sell_close"
                df.iat[i, df.columns.get_loc("signal_price")] = price
                df.iat[i, df.columns.get_loc("signal_reason")] = f"止损({stop_loss*100:.0f}%)"
                in_position = False
                cooldown = 3
                reduce_done = False
                continue

            # 移动止盈
            if highest > entry_price * (1 + trail_trigger):
                trail_stop = highest * (1 - trail_pct)
                if price < trail_stop:
                    profit = (highest / entry_price - 1) * 100
                    df.iat[i, df.columns.get_loc("signal")] = "sell_close"
                    df.iat[i, df.columns.get_loc("signal_price")] = price
                    df.iat[i, df.columns.get_loc("signal_reason")] = f"移动止盈(峰+{profit:.0f}%)"
                    in_position = False
                    cooldown = 3
                    reduce_done = False
                    continue

            # 加仓：评分仍然够高 + 盈利中
            if add_count < max_add and price > entry_price * 1.02:
                score, reason = score_entry(row, prev, p)
                if score >= entry_threshold * 0.8:
                    df.iat[i, df.columns.get_loc("signal")] = "buy_add"
                    df.iat[i, df.columns.get_loc("signal_price")] = price
                    df.iat[i, df.columns.get_loc("signal_reason")] = f"加仓[{score:.1f}]"
                    add_count += 1

            # 减仓：RSI超买（本轮只减一次）
            rsi = row.get("rsi", 50)
            if rsi > p.get("rsi_overbought", 75) and not reduce_done:
                df.iat[i, df.columns.get_loc("signal")] = "sell_reduce"
                df.iat[i, df.columns.get_loc("signal_price")] = price
                df.iat[i, df.columns.get_loc("signal_reason")] = f"RSI超买({rsi:.0f})"
                reduce_done = True

            # 平仓：趋势反转（EMA死叉 + 跌破长期均线）
            if (row.get("ema_s", 0) < row.get("ema_l", 0) and
                prev.get("ema_s", 0) >= prev.get("ema_l", 0)):
                df.iat[i, df.columns.get_loc("signal")] = "sell_close"
                df.iat[i, df.columns.get_loc("signal_price")] = price
                df.iat[i, df.columns.get_loc("signal_reason")] = "EMA死叉"
                in_position = False
                cooldown = 5
                reduce_done = False

    return df


def match_and_run(df: pd.DataFrame, p: dict) -> tuple[pd.DataFrame, str]:
    """一体化：计算指标 + 生成信号"""
    df = compute_indicators(df, p)
    df = generate_signals_v3(df, p)
    return df, "scoring"
