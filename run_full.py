"""全量运行脚本 - 遍历所有股票，筛选年化>20%的标的"""

import sys
import os
import time
from multiprocessing import Pool, cpu_count
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import DATA_DIR_SH, DATA_DIR_SZ, OUTPUT_DIR
from data_loader import load_stock_data, get_stock_list, filter_stock
from indicators import compute_all_indicators
from strategies import match_strategy, generate_signals
from backtest import backtest
from report import save_summary_csv, ensure_output_dir


def process_single(args):
    """处理单只股票（用于多进程）"""
    code, market = args
    try:
        df = load_stock_data(code, market)
        if df is None or not filter_stock(df):
            return None

        df = compute_all_indicators(df)
        strategy = match_strategy(df)
        df = generate_signals(df, strategy)
        bt = backtest(df)

        if bt["total_trades"] == 0:
            return None

        return {
            "code": code,
            "market": market,
            "strategy": strategy,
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


def run_full():
    print("=" * 60)
    print("  全量股票策略回测")
    print("=" * 60)

    # 收集所有任务
    tasks = []
    for market, data_dir in [("SH", DATA_DIR_SH), ("SZ", DATA_DIR_SZ)]:
        codes = get_stock_list(market)
        print(f"{market}: {len(codes)} 只股票")
        for code in codes:
            tasks.append((code, market))

    print(f"\n总计 {len(tasks)} 只股票，开始回测...")
    start = time.time()

    # 多进程处理
    workers = max(1, cpu_count() - 1)
    print(f"使用 {workers} 个进程并行处理\n")

    results = []
    processed = 0
    with Pool(workers) as pool:
        for result in pool.imap_unordered(process_single, tasks, chunksize=100):
            processed += 1
            if processed % 1000 == 0:
                elapsed = time.time() - start
                print(f"  已处理 {processed}/{len(tasks)} ({elapsed:.0f}s)")
            if result is not None:
                results.append(result)

    elapsed = time.time() - start
    print(f"\n回测完成，耗时 {elapsed:.0f}s")
    print(f"有交易信号的股票: {len(results)} 只")

    # 筛选年化>20%
    above_20 = [r for r in results if r["annual_return"] >= 0.20]
    print(f"年化收益>=20%: {len(above_20)} 只")

    # 保存全部结果
    save_summary_csv(results, "full_summary")
    if above_20:
        save_summary_csv(above_20, "target_20pct")

    # 打印Top20
    results.sort(key=lambda x: x["annual_return"], reverse=True)
    print(f"\n{'='*80}")
    print(f"Top 20 股票:")
    print(f"{'代码':<10} {'市场':<4} {'策略':<10} {'年化收益':>8} {'最大回撤':>8} "
          f"{'夏普':>6} {'胜率':>6} {'交易次数':>6}")
    print("-" * 80)
    for r in results[:20]:
        strategy_name = {"accumulation": "机构吸筹", "trend": "趋势跟随", "chip": "筹码突破"}.get(r["strategy"], r["strategy"])
        print(f"{r['code']:<10} {r['market']:<4} {strategy_name:<10} "
              f"{r['annual_return']:>7.1%} {r['max_drawdown']:>7.1%} "
              f"{r['sharpe']:>6.2f} {r['win_rate']:>5.0%} {r['total_trades']:>6}")

    print(f"\n结果保存在: {OUTPUT_DIR}")


if __name__ == "__main__":
    run_full()
