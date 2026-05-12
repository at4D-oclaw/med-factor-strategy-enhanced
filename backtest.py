#!/usr/bin/env python3
"""
回测脚本
运行多因子策略并输出绩效报告
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.data import fetch_all, load_stock_pool, build_date_index, get_trading_dates
from src.regime import RegimeTracker, LABELS, DEFAULT_THRESHOLDS
from src.strategy import run_backtest, calc_metrics, DEFAULT_CONFIGS


def main():
    parser = argparse.ArgumentParser(description="医药多因子策略回测")
    parser.add_argument("--start", default="2024-03-01", help="回测起始日期")
    parser.add_argument("--end", default="2026-04-30", help="回测结束日期")
    parser.add_argument("--pool", default=None, help="股票池配置文件")
    parser.add_argument("--output", default="text", choices=["text", "json"])
    args = parser.parse_args()

    # 加载数据
    pool_path = args.pool or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "config", "stock_pool.json"
    )
    codes = load_stock_pool(pool_path)
    print(f"📡 获取数据中...", file=sys.stderr)
    stocks = fetch_all(codes, date_range=(args.start, args.end))
    print(f"✅ {len(stocks)} 只股票", file=sys.stderr)

    date_idx = build_date_index(stocks)
    all_dates = get_trading_dates(stocks)
    trade_dates = [d for d in all_dates if args.start <= d <= args.end]

    # 运行回测
    tracker = RegimeTracker(confirm_days=3)
    result = run_backtest(stocks, date_idx, trade_dates, tracker)
    metrics = calc_metrics(result["nav"], result["daily_returns"])

    # 输出
    if args.output == "json":
        out = {
            "period": f"{args.start} ~ {args.end}",
            "stocks": len(stocks),
            "trading_days": len(trade_dates),
            "metrics": {k: round(v, 4) for k, v in metrics.items()},
            "regime_log": [
                {"date": d, "regime": r, "metrics": m}
                for d, r, m in result["regime_log"]
            ],
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        m = metrics
        print(f"{'='*60}")
        print(f"回测报告: {args.start} ~ {args.end}")
        print(f"标的数: {len(stocks)} | 交易日: {len(trade_dates)}")
        print(f"{'='*60}")
        print(f"  年化收益:  {m['annual_return']:.1%}")
        print(f"  总收益:    {m['total_return']:.1%}")
        print(f"  Sharpe:    {m['sharpe']:.2f}")
        print(f"  最大回撤:  {m['max_drawdown']:.1%}")
        print(f"  Calmar:    {m['calmar']:.2f}")
        print(f"  波动率:    {m['volatility']:.1%}")
        print(f"  胜率:      {m['win_rate']:.1%}")
        print()
        print(f"状态切换日志:")
        for date, regime, _ in result["regime_log"]:
            print(f"  {date}: → {LABELS[regime]}")


if __name__ == "__main__":
    main()
