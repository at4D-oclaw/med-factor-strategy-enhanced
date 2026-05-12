"""验证脚本 - 用10-20只代表性股票验证策略有效性"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import VALIDATION_STOCKS, OUTPUT_DIR
from data_loader import load_stock_data
from indicators import compute_all_indicators
from strategies import match_strategy, generate_signals
from backtest import backtest
from report import save_signals_csv, plot_stock_signals, generate_full_report


def run_validation():
    print("=" * 50)
    print("  交易策略验证系统 - 代表性股票验证")
    print("=" * 50)

    results = []
    all_data = {}

    for market, codes in VALIDATION_STOCKS.items():
        for code in codes:
            print(f"\n处理 {market}_{code} ...")

            # 加载数据
            df = load_stock_data(code, market)
            if df is None:
                print(f"  ✗ 数据不存在")
                continue
            print(f"  数据: {len(df)} 条 ({df['date'].iloc[0].strftime('%Y-%m-%d')} ~ {df['date'].iloc[-1].strftime('%Y-%m-%d')})")

            # 计算指标
            df = compute_all_indicators(df)

            # 匹配策略
            strategy = match_strategy(df)
            strategy_name = {"accumulation": "机构吸筹", "trend": "趋势跟随", "chip": "筹码突破"}.get(strategy, strategy)
            print(f"  策略: {strategy_name}")

            # 生成信号
            df = generate_signals(df, strategy)
            signal_count = (df["signal"] != "").sum()
            print(f"  信号: {signal_count} 个")

            # 回测
            bt = backtest(df)
            print(f"  年化: {bt['annual_return']:.1%} | 回撤: {bt['max_drawdown']:.1%} | "
                  f"夏普: {bt['sharpe']:.2f} | 胜率: {bt['win_rate']:.0%}")

            # 保存信号CSV
            csv_path = save_signals_csv(df, code, market)
            if csv_path:
                print(f"  CSV: {csv_path}")

            # 保存图表
            chart_path = plot_stock_signals(df, code, market, strategy, bt)
            print(f"  图表: {chart_path}")

            results.append({
                "code": code,
                "market": market,
                "strategy": strategy,
                **{k: v for k, v in bt.items() if k not in ("trades", "equity_curve")},
            })
            all_data[f"{market}_{code}"] = df

    # 生成汇总报告
    generate_full_report(results, all_data)

    print("\n验证完成！输出目录:", OUTPUT_DIR)


if __name__ == "__main__":
    run_validation()
