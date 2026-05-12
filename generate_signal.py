#!/usr/bin/env python3
"""
实时信号生成器
获取最新行情，输出当前持仓建议
"""

import argparse
import json
import os
import sys

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.data import fetch_all, load_stock_pool, build_date_index, get_trading_dates
from src.regime import RegimeTracker, LABELS
from src.strategy import select_stocks, DEFAULT_CONFIGS


def main():
    parser = argparse.ArgumentParser(description="医药多因子策略信号生成器")
    parser.add_argument(
        "--pool", type=str, default=None, help="股票池配置文件路径"
    )
    parser.add_argument(
        "--output", type=str, default="text", choices=["text", "json"],
        help="输出格式"
    )
    args = parser.parse_args()

    # 1. 加载股票池
    if args.pool:
        pool_path = args.pool
    else:
        # 相对于项目根目录
        project_root = os.path.dirname(os.path.abspath(__file__))
        pool_path = os.path.join(project_root, "config", "stock_pool.json")
    codes = load_stock_pool(pool_path)

    # 2. 获取最新数据
    print("📡 正在获取行情数据...", file=sys.stderr)
    stocks = fetch_all(codes)
    print(f"✅ 获取到 {len(stocks)} 只股票", file=sys.stderr)

    if not stocks:
        print("❌ 未获取到任何数据", file=sys.stderr)
        sys.exit(1)

    date_idx = build_date_index(stocks)
    today = max(d for s in stocks.values() for d in s["dates"])

    # 3. 检测市场状态
    tracker = RegimeTracker(confirm_days=3)
    # 模拟最近50个交易日的状态演变
    all_dates = get_trading_dates(stocks)
    recent_dates = [d for d in all_dates if d >= all_dates[-50]]
    for d in recent_dates:
        tracker.update(stocks, date_idx, d)

    regime = tracker.current
    from src.regime import calc_breadth, calc_trend
    breadth = calc_breadth(stocks, date_idx, today)
    trend = calc_trend(stocks, date_idx, today)

    # 4. 选股
    cfg = DEFAULT_CONFIGS[regime]
    selected = select_stocks(stocks, date_idx, today, cfg["top_n"], cfg["weights"])

    # 5. 输出
    if args.output == "json":
        result = {
            "date": today,
            "regime": regime,
            "regime_label": LABELS[regime],
            "breadth": round(breadth, 4),
            "trend": round(trend, 4),
            "invest_pct": cfg["invest_pct"],
            "rebal_freq": cfg["rebal_freq"],
            "holdings": [
                {
                    "rank": i + 1,
                    "code": stock,
                    "price": stocks[stock]["close"][-1],
                    "score": round(score, 4),
                    "factors": {
                        k: round(v, 4) for k, v in factors.items() if v is not None
                    },
                }
                for i, (stock, score, factors) in enumerate(selected)
            ],
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"📊 医药多因子策略信号")
        print(f"📅 {today}")
        print()
        print(f"市场状态: {LABELS[regime]}")
        print(f"宽度: {breadth:.0%} | 趋势: {trend:+.1%}")
        print(f"建议仓位: {cfg['invest_pct']:.0%}")
        print()
        print(f"推荐持仓 ({cfg['top_n']}只):")
        for i, (stock, score, factors) in enumerate(selected):
            price = stocks[stock]["close"][-1]
            m10 = factors.get("mom_10d")
            m20 = factors.get("mom_20d")
            rsi_val = factors.get("rsi")
            m10_s = f"{m10:+.1%}" if m10 else "N/A"
            m20_s = f"{m20:+.1%}" if m20 else "N/A"
            rsi_s = f"{rsi_val:.0f}" if rsi_val else "N/A"
            print(f"  {i+1}. {stock} ¥{price:.2f} | 10d:{m10_s} 20d:{m20_s} RSI:{rsi_s}")

        print()
        print(f"下次调仓: {cfg['rebal_freq']}个交易日后")


if __name__ == "__main__":
    main()
