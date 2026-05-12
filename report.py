"""报表输出模块 - CSV信号文件、汇总报表、可视化图表"""

import os
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from config import OUTPUT_DIR

# 设置中文字体
plt.rcParams["font.sans-serif"] = ["WenQuanYi Zen Hei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def ensure_output_dir(subdir: str = "") -> str:
    path = os.path.join(OUTPUT_DIR, subdir) if subdir else OUTPUT_DIR
    os.makedirs(path, exist_ok=True)
    return path


def save_signals_csv(df: pd.DataFrame, code: str, market: str, subdir: str = "signals"):
    """保存交易信号CSV"""
    out_dir = ensure_output_dir(subdir)
    signals = df[df["signal"] != ""][["date", "open", "high", "low", "close", "volume",
                                       "signal", "signal_price", "signal_reason"]].copy()
    if signals.empty:
        return None
    signals["date"] = signals["date"].dt.strftime("%Y-%m-%d")
    signal_map = {
        "buy_open": "建仓", "buy_add": "加仓",
        "sell_reduce": "减仓", "sell_close": "平仓",
    }
    signals["signal"] = signals["signal"].map(signal_map)
    filepath = os.path.join(out_dir, f"{market}_{code}_signals.csv")
    signals.to_csv(filepath, index=False, encoding="utf-8-sig")
    return filepath


def save_summary_csv(results: list[dict], subdir: str = "summary"):
    """保存绩效汇总表"""
    out_dir = ensure_output_dir(subdir)
    rows = []
    for r in results:
        rows.append({
            "股票代码": r["code"],
            "市场": r["market"],
            "策略": r["strategy"],
            "总收益率": f"{r['total_return']:.2%}",
            "年化收益率": f"{r['annual_return']:.2%}",
            "最大回撤": f"{r['max_drawdown']:.2%}",
            "夏普比率": f"{r['sharpe']:.2f}",
            "胜率": f"{r['win_rate']:.2%}",
            "交易次数": r["total_trades"],
            "最终净值": f"{r['final_equity']:,.0f}",
        })
    summary_df = pd.DataFrame(rows)
    summary_df.sort_values("年化收益率", ascending=False, inplace=True)
    filepath = os.path.join(out_dir, "performance_summary.csv")
    summary_df.to_csv(filepath, index=False, encoding="utf-8-sig")
    return filepath


def plot_stock_signals(df: pd.DataFrame, code: str, market: str, strategy: str,
                       backtest_result: dict, subdir: str = "charts"):
    """绘制K线+信号标注+净值曲线图"""
    out_dir = ensure_output_dir(subdir)

    fig, axes = plt.subplots(3, 1, figsize=(16, 12), gridspec_kw={"height_ratios": [3, 1, 1]})
    fig.suptitle(f"{market}_{code} | 策略: {strategy} | 年化: {backtest_result['annual_return']:.1%}",
                 fontsize=14, fontweight="bold")

    # --- 子图1: K线 + 均线 + 信号 ---
    ax1 = axes[0]
    dates = df["date"]
    ax1.plot(dates, df["close"], color="black", linewidth=0.8, label="收盘价")
    if "ma20" in df.columns:
        ax1.plot(dates, df["ma20"], color="blue", linewidth=0.6, alpha=0.7, label="MA20")
    if "ma60" in df.columns:
        ax1.plot(dates, df["ma60"], color="orange", linewidth=0.6, alpha=0.7, label="MA60")

    # 信号标注
    signal_styles = {
        "buy_open": ("^", "red", "建仓", 12),
        "buy_add": ("^", "orange", "加仓", 10),
        "sell_reduce": ("v", "green", "减仓", 10),
        "sell_close": ("v", "blue", "平仓", 12),
    }
    for sig, (marker, color, label, size) in signal_styles.items():
        mask = df["signal"] == sig
        if mask.any():
            ax1.scatter(dates[mask], df.loc[mask, "close"],
                       marker=marker, color=color, s=size**2, label=label, zorder=5)

    ax1.legend(loc="upper left", fontsize=8)
    ax1.set_ylabel("价格")
    ax1.grid(True, alpha=0.3)

    # --- 子图2: 成交量 ---
    ax2 = axes[1]
    colors = ["red" if df["close"].iloc[i] >= df["open"].iloc[i] else "green"
              for i in range(len(df))]
    ax2.bar(dates, df["volume"], color=colors, alpha=0.6, width=1)
    ax2.set_ylabel("成交量")
    ax2.grid(True, alpha=0.3)

    # --- 子图3: 净值曲线 ---
    ax3 = axes[2]
    eq = backtest_result.get("equity_curve")
    if eq is not None and not eq.empty:
        ax3.plot(eq["date"], eq["equity"] / 1e6, color="royalblue", linewidth=1)
        ax3.axhline(y=1.0, color="gray", linestyle="--", alpha=0.5)
        ax3.set_ylabel("净值(百万)")
        ax3.fill_between(eq["date"], 1.0, eq["equity"] / 1e6,
                         where=eq["equity"] / 1e6 >= 1.0, alpha=0.1, color="red")
        ax3.fill_between(eq["date"], 1.0, eq["equity"] / 1e6,
                         where=eq["equity"] / 1e6 < 1.0, alpha=0.1, color="green")
    ax3.grid(True, alpha=0.3)
    ax3.set_xlabel("日期")

    for ax in axes:
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha="right", fontsize=7)

    plt.tight_layout()
    filepath = os.path.join(out_dir, f"{market}_{code}_{strategy}.png")
    fig.savefig(filepath, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return filepath


def generate_full_report(results: list[dict], all_data: dict):
    """生成完整报告"""
    print("\n" + "=" * 70)
    print("                        交易策略回测报告")
    print("=" * 70)

    # 排序
    results.sort(key=lambda x: x["annual_return"], reverse=True)

    # 绩效汇总
    print(f"\n{'代码':<10} {'市场':<4} {'策略':<10} {'年化收益':>8} {'最大回撤':>8} "
          f"{'夏普':>6} {'胜率':>6} {'交易次数':>6}")
    print("-" * 70)
    for r in results:
        strategy_name = {"accumulation": "机构吸筹", "trend": "趋势跟随", "chip": "筹码突破"}.get(r["strategy"], r["strategy"])
        print(f"{r['code']:<10} {r['market']:<4} {strategy_name:<10} "
              f"{r['annual_return']:>7.1%} {r['max_drawdown']:>7.1%} "
              f"{r['sharpe']:>6.2f} {r['win_rate']:>5.0%} {r['total_trades']:>6}")

    # 统计
    annual_returns = [r["annual_return"] for r in results]
    above_20 = sum(1 for r in annual_returns if r >= 0.20)
    print(f"\n总计 {len(results)} 只股票，年化>20%的有 {above_20} 只 ({above_20/len(results)*100:.0f}%)")
    print(f"平均年化收益: {np.mean(annual_returns):.1%}")
    print(f"中位数年化收益: {np.median(annual_returns):.1%}")

    # 保存文件
    summary_path = save_summary_csv(results)
    print(f"\n汇总报表: {summary_path}")
