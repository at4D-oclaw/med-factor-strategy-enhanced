"""全量回测 V3 - 评分制策略"""

import sys, os, time, json
from multiprocessing import Pool, cpu_count
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
from data_loader import load_stock_data, get_stock_list
from strategies_v3 import compute_indicators, generate_signals_v3
from backtest_v2 import backtest_v2
import report
from config import DATA_DIR_SH, DATA_DIR_SZ

import os
OUTPUT_DIR_V3 = os.getenv('OUTPUT_DIR_V3', './output_v3')


def _run_one(args):
    code, market, params = args
    try:
        df = load_stock_data(code, market)
        if df is None:
            return None
        # 放宽过滤：只检查数据量和价格
        if len(df) < 120 or df["close"].iloc[-1] < 1.0:
            return None
        df = compute_indicators(df, params)
        df = generate_signals_v3(df, params)
        bt = backtest_v2(df, params)
        if bt["total_trades"] == 0:
            return None
        return {
            "code": code, "market": market, "strategy": "scoring",
            "total_return": bt["total_return"],
            "annual_return": bt["annual_return"],
            "max_drawdown": bt["max_drawdown"],
            "sharpe": bt["sharpe"],
            "win_rate": bt["win_rate"],
            "total_trades": bt["total_trades"],
            "final_equity": bt["final_equity"],
        }
    except Exception as e:
        return None


def main():
    # 加载最优参数
    params_path = os.path.join(os.path.dirname(__file__), "best_params_v3.json")
    with open(params_path) as f:
        best_params = json.load(f)
    # 降低入场阈值以覆盖更多股票
    best_params["entry_threshold"] = 2.0
    best_params["max_add_times"] = 2
    best_params["chip_period"] = 60
    best_params["rsi_period"] = 14
    best_params["rsi_oversold"] = 35
    best_params["rsi_overbought"] = 75

    print("=" * 60)
    print("  V3 全量回测 - 评分制策略")
    print("=" * 60)
    print(f"参数: {json.dumps(best_params, indent=2)}\n")

    # 收集任务
    tasks = []
    for market, d in [("SH", DATA_DIR_SH), ("SZ", DATA_DIR_SZ)]:
        codes = get_stock_list(market)
        print(f"{market}: {len(codes)} 只")
        for code in codes:
            tasks.append((code, market, best_params))
    print(f"总计: {len(tasks)} 只\n")

    # 多进程
    workers = max(1, cpu_count() - 1)
    results = []
    start = time.time()
    with Pool(workers) as pool:
        for r in pool.imap_unordered(_run_one, tasks, chunksize=100):
            if r is not None:
                results.append(r)
            if len(results) % 100 == 0 and len(results) > 0:
                elapsed = time.time() - start
                print(f"  已找到 {len(results)} 只有效股票 ({elapsed:.0f}s)")

    elapsed = time.time() - start
    print(f"\n完成，耗时 {elapsed:.0f}s")
    print(f"有效股票: {len(results)}")

    # 统计
    annuals = [r["annual_return"] for r in results]
    above_20 = [r for r in results if r["annual_return"] >= 0.20]
    above_10 = [r for r in results if r["annual_return"] >= 0.10]
    print(f"年化>20%: {len(above_20)} 只 ({len(above_20)/len(results)*100:.1f}%)")
    print(f"年化>10%: {len(above_10)} 只 ({len(above_10)/len(results)*100:.1f}%)")
    print(f"平均年化: {np.nanmean(annuals):.1%}")
    print(f"中位数年化: {np.nanmedian(annuals):.1%}")

    # 排序输出
    results.sort(key=lambda x: x["annual_return"], reverse=True)

    # 保存结果
    os.makedirs(OUTPUT_DIR_V3, exist_ok=True)
    report.OUTPUT_DIR = OUTPUT_DIR_V3

    # 全量结果
    report.save_summary_csv(results, "full_summary")

    # 20%以上
    if above_20:
        report.save_summary_csv(above_20, "target_20pct")

    # Top 50
    report.save_summary_csv(results[:50], "top50")

    # 打印Top 30
    print(f"\n{'='*95}")
    print(f"Top 30:")
    print(f"{'#':<4} {'代码':<10} {'市场':<4} {'年化':>8} {'总收益':>8} {'回撤':>8} {'夏普':>6} {'胜率':>6} {'交易':>5}")
    print("-" * 95)
    for i, r in enumerate(results[:30]):
        print(f"{i+1:<4} {r['code']:<10} {r['market']:<4} "
              f"{r['annual_return']:>7.1%} {r['total_return']:>7.1%} "
              f"{r['max_drawdown']:>7.1%} {r['sharpe']:>6.2f} "
              f"{r['win_rate']:>5.0%} {r['total_trades']:>5}")

    print(f"\n结果保存在: {OUTPUT_DIR_V3}")


if __name__ == "__main__":
    main()
