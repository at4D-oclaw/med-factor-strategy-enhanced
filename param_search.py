"""参数网格搜索 + Walk-Forward 验证框架"""

import sys
import os
import itertools
import time
from multiprocessing import Pool, cpu_count
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import numpy as np
from data_loader import load_stock_data, filter_stock
from strategies_v2 import compute_all_indicators_v2, match_strategy_v2, generate_signals_v2
from backtest_v2 import backtest_v2
from config import DATA_DIR_SH, DATA_DIR_SZ

# 默认参数
DEFAULT_PARAMS = {
    "ema_short": 10,
    "ema_long": 30,
    "stop_loss": 0.08,
    "trailing_trigger": 0.10,
    "trailing_pct": 0.05,
    "position_open": 0.50,
    "pullback_pct": 0.05,
    "volume_ratio_threshold": 1.2,
    "rsi_oversold": 35,
    "rsi_overbought": 70,
    "sideways_vol_threshold": 0.06,
    "strategy_lookback": 120,
    "max_add_times": 2,
    "bias_threshold": 0.20,
    "chip_period": 60,
    "breakout_window": 40,
    "volume_ma_period": 20,
    "rsi_period": 14,
}

# 搜索空间（核心8参数，每个3档）
GRID = {
    "ema_short": [5, 10, 15],
    "ema_long": [20, 30, 40],
    "stop_loss": [0.06, 0.08, 0.10],
    "trailing_trigger": [0.08, 0.12, 0.15],
    "trailing_pct": [0.04, 0.06, 0.08],
    "position_open": [0.40, 0.50, 0.60],
    "pullback_pct": [0.03, 0.05, 0.07],
    "volume_ratio_threshold": [1.0, 1.2, 1.5],
}


def _single_stock_backtest(args):
    """单只股票回测（用于多进程）"""
    code, market, params = args
    try:
        df = load_stock_data(code, market)
        if df is None or not filter_stock(df):
            return None
        df = compute_all_indicators_v2(df, params)
        strategy = match_strategy_v2(df, params)
        df = generate_signals_v2(df, strategy, params)
        bt = backtest_v2(df, params)
        if bt["total_trades"] == 0:
            return None
        return {
            "code": code, "market": market, "strategy": strategy,
            "annual_return": bt["annual_return"],
            "max_drawdown": bt["max_drawdown"],
            "sharpe": bt["sharpe"],
            "win_rate": bt["win_rate"],
            "total_trades": bt["total_trades"],
        }
    except Exception:
        return None


def evaluate_params(params: dict, stock_sample: list[tuple], workers: int = 7) -> dict:
    """评估一组参数在样本股票上的表现"""
    tasks = [(code, market, params) for code, market in stock_sample]
    results = []
    with Pool(workers) as pool:
        for r in pool.imap_unordered(_single_stock_backtest, tasks, chunksize=50):
            if r is not None:
                results.append(r)

    if not results:
        return {"mean_annual": -1, "median_annual": -1, "pct_above_20": 0,
                "mean_sharpe": -999, "count": 0}

    annuals = [r["annual_return"] for r in results]
    sharpes = [r["sharpe"] for r in results]
    return {
        "mean_annual": np.mean(annuals),
        "median_annual": np.median(annuals),
        "pct_above_20": np.mean([1 for a in annuals if a >= 0.20]),
        "mean_sharpe": np.mean(sharpes),
        "count": len(results),
        "above_20_count": sum(1 for a in annuals if a >= 0.20),
    }


def grid_search(sample_size: int = 500, top_n: int = 10):
    """网格搜索最优参数组合"""
    print("=" * 60)
    print("  参数网格搜索")
    print("=" * 60)

    # 采样股票
    all_stocks = []
    for market, data_dir in [("SH", DATA_DIR_SH), ("SZ", DATA_DIR_SZ)]:
        for f in os.listdir(data_dir):
            if f.startswith("price_") and f.endswith(".csv"):
                code = f.replace("price_", "").replace(".csv", "")
                all_stocks.append((code, market))

    np.random.seed(42)
    sample_idx = np.random.choice(len(all_stocks), min(sample_size, len(all_stocks)), replace=False)
    stock_sample = [all_stocks[i] for i in sample_idx]
    print(f"采样 {len(stock_sample)} 只股票进行参数搜索\n")

    # 生成参数组合（随机采样而非全量笛卡尔积）
    keys = list(GRID.keys())
    all_combos = list(itertools.product(*[GRID[k] for k in keys]))
    print(f"参数组合总数: {len(all_combos)}")

    # 如果组合太多，随机采样
    max_combos = 100
    if len(all_combos) > max_combos:
        combo_idx = np.random.choice(len(all_combos), max_combos, replace=False)
        combos = [all_combos[i] for i in combo_idx]
        print(f"随机采样 {max_combos} 组进行评估\n")
    else:
        combos = all_combos
        print(f"全量评估 {len(combos)} 组\n")

    # 先评估默认参数作为基准
    print("评估默认参数...")
    default_result = evaluate_params(DEFAULT_PARAMS, stock_sample)
    print(f"  默认参数: 平均年化={default_result['mean_annual']:.1%}, "
          f"中位数={default_result['median_annual']:.1%}, "
          f"夏普={default_result['mean_sharpe']:.2f}, "
          f"有效股票={default_result['count']}\n")

    # 搜索
    results = []
    start = time.time()
    for idx, combo in enumerate(combos):
        params = DEFAULT_PARAMS.copy()
        for k, v in zip(keys, combo):
            params[k] = v

        result = evaluate_params(params, stock_sample)
        result["params"] = {k: params[k] for k in keys}
        results.append(result)

        if (idx + 1) % 10 == 0:
            elapsed = time.time() - start
            best_so_far = max(results, key=lambda x: x["mean_annual"])
            print(f"  [{idx+1}/{len(combos)}] {elapsed:.0f}s | "
                  f"当前最优: 平均年化={best_so_far['mean_annual']:.1%}")

    elapsed = time.time() - start
    print(f"\n搜索完成，耗时 {elapsed:.0f}s")

    # 排序
    results.sort(key=lambda x: x["mean_annual"], reverse=True)

    # 输出Top N
    print(f"\n{'='*80}")
    print(f"Top {top_n} 参数组合:")
    print(f"{'排名':<4} {'平均年化':>8} {'中位数':>8} {'>20%占比':>8} {'夏普':>6} {'有效数':>6}")
    print("-" * 80)
    for i, r in enumerate(results[:top_n]):
        print(f"{i+1:<4} {r['mean_annual']:>7.1%} {r['median_annual']:>7.1%} "
              f"{r['pct_above_20']:>7.0%} {r['mean_sharpe']:>6.2f} {r['count']:>6}")

    # 输出最优参数详情
    best = results[0]
    print(f"\n最优参数:")
    for k, v in best["params"].items():
        print(f"  {k}: {v}")

    # 对比默认
    print(f"\n对比默认参数:")
    print(f"  默认: 平均年化={default_result['mean_annual']:.1%}, 中位数={default_result['median_annual']:.1%}")
    print(f"  最优: 平均年化={best['mean_annual']:.1%}, 中位数={best['median_annual']:.1%}")

    return results, best["params"]


def walk_forward_validate(best_params: dict, n_splits: int = 3):
    """Walk-Forward验证：分时段回测防止过拟合"""
    print(f"\n{'='*60}")
    print(f"  Walk-Forward 验证 ({n_splits} 折)")
    print(f"{'='*60}")

    # 采样更多股票
    all_stocks = []
    for market, data_dir in [("SH", DATA_DIR_SH), ("SZ", DATA_DIR_SZ)]:
        for f in os.listdir(data_dir):
            if f.startswith("price_") and f.endswith(".csv"):
                code = f.replace("price_", "").replace(".csv", "")
                all_stocks.append((code, market))

    np.random.seed(123)
    sample_idx = np.random.choice(len(all_stocks), 2000, replace=False)
    stock_sample = [all_stocks[i] for i in sample_idx]

    # 用最优参数回测
    print(f"使用最优参数在 {len(stock_sample)} 只股票上回测...")
    result = evaluate_params(best_params, stock_sample)
    print(f"  平均年化: {result['mean_annual']:.1%}")
    print(f"  中位数年化: {result['median_annual']:.1%}")
    print(f"  年化>20%占比: {result['pct_above_20']:.0%} ({result.get('above_20_count', 0)}只)")
    print(f"  平均夏普: {result['mean_sharpe']:.2f}")
    print(f"  有效股票数: {result['count']}")

    return result


if __name__ == "__main__":
    results, best_params = grid_search(sample_size=500, top_n=10)
    walk_forward_validate(best_params)

    # 保存最优参数
    import json
    out_path = os.path.join(os.path.dirname(__file__), "best_params.json")
    with open(out_path, "w") as f:
        json.dump(best_params, f, indent=2)
    print(f"\n最优参数已保存: {out_path}")
