#!/usr/bin/env python3
"""
快速上手示例
演示如何使用策略 API
"""

import os
import sys

# 添加项目根目录
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.data import fetch_all, load_stock_pool, build_date_index, get_trading_dates
from src.regime import RegimeTracker, MarketRegime, LABELS, calc_breadth, calc_trend
from src.strategy import select_stocks, DEFAULT_CONFIGS, calc_metrics, run_backtest
from src.factors import compute_all


def example_signal():
    """示例1: 获取实时信号"""
    print("=" * 50)
    print("示例1: 实时信号")
    print("=" * 50)

    # 加载股票池
    codes = load_stock_pool()
    print(f"股票池: {len(codes)} 只")

    # 获取数据
    stocks = fetch_all(codes[:20])  # 示例只用前20只
    date_idx = build_date_index(stocks)
    today = max(d for s in stocks.values() for d in s["dates"])
    print(f"最新日期: {today}")

    # 检测状态
    breadth = calc_breadth(stocks, date_idx, today)
    trend = calc_trend(stocks, date_idx, today)
    print(f"市场宽度: {breadth:.0%}")
    print(f"市场趋势: {trend:+.1%}")

    # 选股（用中性模式配置）
    cfg = DEFAULT_CONFIGS[MarketRegime.NEUTRAL]
    selected = select_stocks(stocks, date_idx, today, cfg["top_n"], cfg["weights"])
    print(f"\n推荐持仓:")
    for i, (stock, score, factors) in enumerate(selected):
        print(f"  {i+1}. {stock} 得分={score:.3f}")


def example_factors():
    """示例2: 查看单只股票因子"""
    print("\n" + "=" * 50)
    print("示例2: 因子明细")
    print("=" * 50)

    codes = [["600276", "SH"]]  # 恒瑞医药
    stocks = fetch_all(codes)
    date_idx = build_date_index(stocks)

    key = "600276.SH"
    today = max(stocks[key]["dates"])
    idx = date_idx[key][today]

    closes = stocks[key]["close"][:idx+1]
    volumes = stocks[key]["volume"][:idx+1]
    highs = stocks[key]["high"][:idx+1]

    factors = compute_all(closes, volumes, highs)
    print(f"\n{key} 因子值 ({today}):")
    for name, val in sorted(factors.items()):
        if val is not None:
            print(f"  {name:<12}: {val:>+.4f}")


def example_backtest():
    """示例3: 简单回测"""
    print("\n" + "=" * 50)
    print("示例3: 回测")
    print("=" * 50)

    codes = load_stock_pool()
    stocks = fetch_all(codes, date_range=("2025-01-01", "2026-04-30"))
    date_idx = build_date_index(stocks)
    trade_dates = [d for d in get_trading_dates(stocks) if d >= "2025-01-01"]

    tracker = RegimeTracker(confirm_days=3)
    result = run_backtest(stocks, date_idx, trade_dates, tracker)
    metrics = calc_metrics(result["nav"], result["daily_returns"])

    m = metrics
    print(f"  年化收益: {m['annual_return']:.1%}")
    print(f"  最大回撤: {m['max_drawdown']:.1%}")
    print(f"  Sharpe:   {m['sharpe']:.2f}")


if __name__ == "__main__":
    example_signal()
    example_factors()
    # example_backtest()  # 取消注释运行完整回测（耗时较长）
