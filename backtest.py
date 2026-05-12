"""回测引擎"""

import pandas as pd
import numpy as np
from config import (
    INITIAL_CAPITAL, COMMISSION_RATE, SLIPPAGE_RATE,
    POSITION_OPEN, POSITION_ADD, POSITION_MAX, MAX_ADD_TIMES,
)


def backtest(df: pd.DataFrame) -> dict:
    """执行回测，返回绩效指标"""
    signals = df[df["signal"] != ""].copy()
    if signals.empty:
        return _empty_result()

    capital = INITIAL_CAPITAL
    position = 0          # 持股数量
    position_cost = 0.0   # 持仓成本
    add_count = 0
    trades = []
    equity_curve = []
    peak_equity = INITIAL_CAPITAL
    max_drawdown = 0.0

    for i in range(len(df)):
        row = df.iloc[i]
        price = row["close"]
        signal = row["signal"]
        sig_price = row["signal_price"] if row["signal_price"] > 0 else price

        # 计算当日净值
        equity = capital + position * price
        equity_curve.append({"date": row["date"], "equity": equity})
        if equity > peak_equity:
            peak_equity = equity
        dd = (peak_equity - equity) / peak_equity if peak_equity > 0 else 0
        if dd > max_drawdown:
            max_drawdown = dd

        if signal == "":
            continue

        exec_price = sig_price * (1 + SLIPPAGE_RATE if "buy" in signal else 1 - SLIPPAGE_RATE)

        if signal == "buy_open":
            amount = capital * POSITION_OPEN
            shares = int(amount / exec_price / 100) * 100  # 整手
            if shares > 0:
                cost = shares * exec_price * (1 + COMMISSION_RATE)
                capital -= cost
                position = shares
                position_cost = exec_price
                add_count = 0
                trades.append({"date": row["date"], "action": "建仓", "price": exec_price,
                               "shares": shares, "cost": cost})

        elif signal == "buy_add":
            if add_count < MAX_ADD_TIMES:
                total_value = capital + position * price
                max_add_value = total_value * POSITION_MAX - position * price
                amount = min(capital * POSITION_ADD, max_add_value)
                shares = int(amount / exec_price / 100) * 100
                if shares > 0:
                    cost = shares * exec_price * (1 + COMMISSION_RATE)
                    capital -= cost
                    position_cost = (position_cost * position + exec_price * shares) / (position + shares)
                    position += shares
                    add_count += 1
                    trades.append({"date": row["date"], "action": "加仓", "price": exec_price,
                                   "shares": shares, "cost": cost})

        elif signal == "sell_reduce":
            sell_shares = int(position * 0.5 / 100) * 100  # 减仓50%
            if sell_shares > 0:
                revenue = sell_shares * exec_price * (1 - COMMISSION_RATE)
                capital += revenue
                position -= sell_shares
                profit = (exec_price - position_cost) / position_cost if position_cost > 0 else 0
                trades.append({"date": row["date"], "action": "减仓", "price": exec_price,
                               "shares": sell_shares, "revenue": revenue, "profit_pct": profit})

        elif signal == "sell_close":
            if position > 0:
                revenue = position * exec_price * (1 - COMMISSION_RATE)
                profit = (exec_price - position_cost) / position_cost if position_cost > 0 else 0
                capital += revenue
                trades.append({"date": row["date"], "action": "平仓", "price": exec_price,
                               "shares": position, "revenue": revenue, "profit_pct": profit})
                position = 0
                position_cost = 0.0
                add_count = 0

    # 最终净值
    final_price = df["close"].iloc[-1]
    final_equity = capital + position * final_price
    equity_df = pd.DataFrame(equity_curve)

    # 计算年化收益
    days = (df["date"].iloc[-1] - df["date"].iloc[0]).days
    years = days / 365.25 if days > 0 else 1
    total_return = (final_equity - INITIAL_CAPITAL) / INITIAL_CAPITAL
    annual_return = (1 + total_return) ** (1 / years) - 1 if years > 0 else 0

    # 夏普比率（假设无风险利率3%）
    if len(equity_df) > 1:
        daily_returns = equity_df["equity"].pct_change().dropna()
        if daily_returns.std() > 0:
            sharpe = (daily_returns.mean() - 0.03 / 252) / daily_returns.std() * np.sqrt(252)
        else:
            sharpe = 0.0
    else:
        sharpe = 0.0

    # 胜率
    close_trades = [t for t in trades if t["action"] == "平仓"]
    win_trades = [t for t in close_trades if t.get("profit_pct", 0) > 0]
    win_rate = len(win_trades) / len(close_trades) if close_trades else 0

    return {
        "total_return": total_return,
        "annual_return": annual_return,
        "max_drawdown": max_drawdown,
        "sharpe": sharpe,
        "win_rate": win_rate,
        "total_trades": len(close_trades),
        "final_equity": final_equity,
        "trades": trades,
        "equity_curve": equity_df,
    }


def _empty_result() -> dict:
    return {
        "total_return": 0.0,
        "annual_return": 0.0,
        "max_drawdown": 0.0,
        "sharpe": 0.0,
        "win_rate": 0.0,
        "total_trades": 0,
        "final_equity": INITIAL_CAPITAL,
        "trades": [],
        "equity_curve": pd.DataFrame(),
    }
