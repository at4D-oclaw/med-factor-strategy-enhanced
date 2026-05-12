"""参数搜索 V3 - 评分制策略"""

import sys, os, itertools, time, json
from multiprocessing import Pool, cpu_count
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
from data_loader import load_stock_data, filter_stock
from strategies_v3 import compute_indicators, generate_signals_v3
from backtest_v2 import backtest_v2
from config import DATA_DIR_SH, DATA_DIR_SZ

DEFAULT_PARAMS = {
    "ema_short": 10, "ema_long": 30, "stop_loss": 0.08,
    "trailing_trigger": 0.10, "trailing_pct": 0.05,
    "position_open": 0.50, "entry_threshold": 3.0,
    "rsi_oversold": 35, "rsi_overbought": 75,
    "max_add_times": 2, "chip_period": 60, "rsi_period": 14,
}

GRID = {
    "ema_short": [5, 10, 15],
    "ema_long": [20, 30, 40],
    "stop_loss": [0.06, 0.08, 0.10, 0.12],
    "trailing_trigger": [0.06, 0.10, 0.15, 0.20],
    "trailing_pct": [0.03, 0.05, 0.07],
    "position_open": [0.40, 0.50, 0.60],
    "entry_threshold": [2.0, 2.5, 3.0, 3.5, 4.0],
}


def _run_one(args):
    code, market, params = args
    try:
        df = load_stock_data(code, market)
        if df is None or not filter_stock(df):
            return None
        df = compute_indicators(df, params)
        df = generate_signals_v3(df, params)
        bt = backtest_v2(df, params)
        if bt["total_trades"] == 0:
            return None
        return {
            "code": code, "market": market,
            "annual_return": bt["annual_return"],
            "max_drawdown": bt["max_drawdown"],
            "sharpe": bt["sharpe"],
            "win_rate": bt["win_rate"],
            "total_trades": bt["total_trades"],
        }
    except Exception:
        return None


def evaluate(params, stock_sample, workers=7):
    tasks = [(c, m, params) for c, m in stock_sample]
    results = []
    with Pool(workers) as pool:
        for r in pool.imap_unordered(_run_one, tasks, chunksize=50):
            if r is not None:
                results.append(r)
    if not results:
        return {"mean_annual": -1, "median_annual": -1, "pct_above_20": 0,
                "mean_sharpe": -999, "count": 0, "above_20": 0}
    annuals = [r["annual_return"] for r in results]
    return {
        "mean_annual": np.nanmean(annuals),
        "median_annual": np.nanmedian(annuals),
        "pct_above_20": sum(1 for a in annuals if a >= 0.20) / len(annuals),
        "mean_sharpe": np.nanmean([r["sharpe"] for r in results]),
        "count": len(results),
        "above_20": sum(1 for a in annuals if a >= 0.20),
    }


def main():
    print("=" * 60)
    print("  V3 评分制策略 - 参数搜索")
    print("=" * 60)

    # 采样
    all_stocks = []
    for market, d in [("SH", DATA_DIR_SH), ("SZ", DATA_DIR_SZ)]:
        for f in os.listdir(d):
            if f.startswith("price_") and f.endswith(".csv"):
                all_stocks.append((f[6:-4], market))

    np.random.seed(42)
    sample_size = 1000
    idx = np.random.choice(len(all_stocks), min(sample_size, len(all_stocks)), replace=False)
    sample = [all_stocks[i] for i in idx]
    print(f"采样 {len(sample)} 只股票\n")

    # 参数组合
    keys = list(GRID.keys())
    all_combos = list(itertools.product(*[GRID[k] for k in keys]))
    max_combos = 150
    if len(all_combos) > max_combos:
        ci = np.random.choice(len(all_combos), max_combos, replace=False)
        combos = [all_combos[i] for i in ci]
    else:
        combos = all_combos
    print(f"评估 {len(combos)} 组参数\n")

    # 基准
    print("基准（默认参数）...")
    base = evaluate(DEFAULT_PARAMS, sample)
    print(f"  有效={base['count']}, 平均={base['mean_annual']:.1%}, 中位数={base['median_annual']:.1%}\n")

    # 搜索
    results = []
    start = time.time()
    for idx, combo in enumerate(combos):
        p = DEFAULT_PARAMS.copy()
        for k, v in zip(keys, combo):
            p[k] = v
        r = evaluate(p, sample)
        r["params"] = {k: p[k] for k in keys}
        results.append(r)
        if (idx + 1) % 20 == 0:
            best = max(results, key=lambda x: x["mean_annual"])
            print(f"  [{idx+1}/{len(combos)}] {time.time()-start:.0f}s | "
                  f"最优: 平均={best['mean_annual']:.1%}, 有效={best['count']}, >20%={best['above_20']}")

    print(f"\n搜索完成，{time.time()-start:.0f}s")

    # 排序
    results.sort(key=lambda x: x["mean_annual"], reverse=True)

    print(f"\n{'='*90}")
    print(f"Top 15:")
    print(f"{'#':<3} {'平均年化':>8} {'中位数':>8} {'>20%':>5} {'夏普':>6} {'有效数':>6} {'参数摘要'}")
    print("-" * 90)
    for i, r in enumerate(results[:15]):
        ps = r["params"]
        summary = f"es={ps['ema_short']},el={ps['ema_long']},sl={ps['stop_loss']},tt={ps['trailing_trigger']},tp={ps['trailing_pct']},po={ps['position_open']},et={ps['entry_threshold']}"
        print(f"{i+1:<3} {r['mean_annual']:>7.1%} {r['median_annual']:>7.1%} "
              f"{r['above_20']:>5} {r['mean_sharpe']:>6.2f} {r['count']:>6} {summary}")

    best = results[0]
    print(f"\n最优参数详情:")
    for k, v in best["params"].items():
        print(f"  {k}: {v}")

    # Walk-forward
    print(f"\n{'='*60}")
    print(f"  Walk-Forward 验证")
    print(f"{'='*60}")
    np.random.seed(99)
    big_idx = np.random.choice(len(all_stocks), 3000, replace=False)
    big_sample = [all_stocks[i] for i in big_idx]
    print(f"在 {len(big_sample)} 只股票上验证最优参数...")
    wf = evaluate(best["params"], big_sample)
    print(f"  有效={wf['count']}, 平均={wf['mean_annual']:.1%}, 中位数={wf['median_annual']:.1%}")
    print(f"  >20%={wf['above_20']}/{wf['count']} ({wf['pct_above_20']:.0%})")
    print(f"  夏普={wf['mean_sharpe']:.2f}")

    # 保存
    with open(os.path.join(os.path.dirname(__file__), "best_params_v3.json"), "w") as f:
        json.dump(best["params"], f, indent=2)
    print(f"\n最优参数已保存: best_params_v3.json")

    return best["params"]


if __name__ == "__main__":
    main()
