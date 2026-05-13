#!/usr/bin/env python3
"""
增强策略回测脚本
验证完整策略流程的性能表现
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.strategy_generator import EnhancedStrategyGenerator
from src.weight_engine import get_weight_engine


class EnhancedStrategyBacktest:
    """增强策略回测器"""

    def __init__(self):
        self.generator = EnhancedStrategyGenerator()
        self.weight_engine = get_weight_engine()

    def run_backtest(self, symbols: list, start_date: str, end_date: str,
                    market_regimes: dict) -> dict:
        """执行回测

        Args:
            symbols: 股票池
            start_date: 开始日期
            end_date: 结束日期
            market_regimes: 市场状态映射 {日期: 'BULL'/'NEUTRAL'/'BEAR'}

        Returns:
            回测结果字典
        """
        results = {
            "trades": [],
            "performance": {},
            "regime_performance": {}
        }

        # 模拟每日交易
        current_capital = 1_000_000  # 初始资金100万
        positions = {}  # 持仓记录

        for date, regime in market_regimes.items():
            print(f"\n{date} {regime}市场")

            # 生成信号
            signal = self.generator.generate_signals(symbols, regime)
            selected_symbols = signal["selected_symbols"]

            # 执行调仓
            trade_result = self._execute_trade(
                date, regime, symbols, selected_symbols,
                current_capital, positions
            )

            results["trades"].append(trade_result)
            current_capital = trade_result["capital_after"]
            positions = trade_result["positions"]

            # 记录性能
            if regime not in results["regime_performance"]:
                results["regime_performance"][regime] = []
            results["regime_performance"][regime].append({
                "date": date,
                "capital": current_capital,
                "positions": len([p for p in positions.values() if p > 0])
            })

        # 计算总体绩效
        results["performance"] = self._calculate_performance(results["trades"])
        return results

    def _execute_trade(self, date, regime, all_symbols, selected_symbols,
                      capital, positions):
        """执行单次交易"""
        trade_log = {
            "date": date,
            "regime": regime,
            "total_capital": capital,
            "positions_before": positions.copy(),
            "selected_symbols": selected_symbols
        }

        # 卖出非选中股票
        for symbol in all_symbols:
            if symbol not in selected_symbols and positions.get(symbol, 0) > 0:
                sell_amount = positions[symbol]
                positions[symbol] = 0
                trade_log[f"sell_{symbol}"] = sell_amount

        # 买入选中股票（平均分配资金）
        remaining_capital = capital
        for symbol in selected_symbols:
            # 模拟买入价格（实际应从数据获取）
            buy_price = 10.0 + hash(symbol) % 50  # 模拟价格
            max_shares = int(remaining_capital / buy_price)
            if max_shares > 0:
                shares = min(max_shares, int(capital * 0.1 / buy_price))  # 单票≤10%
                cost = shares * buy_price
                positions[symbol] = shares
                remaining_capital -= cost
                trade_log[f"buy_{symbol}"] = {"shares": shares, "cost": cost}

        trade_log["positions_after"] = positions.copy()
        trade_log["capital_after"] = remaining_capital
        trade_log["cash_ratio"] = remaining_capital / capital

        return trade_log

    def _calculate_performance(self, trades):
        """计算绩效指标"""
        if not trades:
            return {}

        # 总收益率
        initial = trades[0]["total_capital"]
        final = trades[-1]["capital_after"]
        total_return = (final - initial) / initial

        # 年化收益率（假设6个月周期）
        days = len(trades)  # 简化为交易日数
        annualized_return = (1 + total_return) ** (365 / days) - 1

        # 最大回撤
        peak = initial
        max_drawdown = 0
        for trade in trades:
            capital = trade["capital_after"]
            if capital > peak:
                peak = capital
            drawdown = (peak - capital) / peak
            if drawdown > max_drawdown:
                max_drawdown = drawdown

        return {
            "initial_capital": initial,
            "final_capital": final,
            "total_return": total_return,
            "annualized_return": annualized_return,
            "max_drawdown": max_drawdown,
            "trade_count": len(trades),
            "avg_cash_ratio": sum(t["cash_ratio"] for t in trades) / len(trades)
        }


if __name__ == "__main__":
    # 示例回测配置
    test_symbols = ["600276", "300142", "000963", "600196", "600867"]

    # 模拟6个月的市场状态
    market_regimes = {
        f"2026-01-{i+1:02d}": "NEUTRAL" for i in range(10)
    }
    market_regimes.update({
        f"2026-02-{i+1:02d}": "BULL" for i in range(10)
    })
    market_regimes.update({
        f"2026-03-{i+1:02d}": "NEUTRAL" for i in range(10)
    })

    # 执行回测
    backtest = EnhancedStrategyBacktest()
    result = backtest.run_backtest(
        symbols=test_symbols,
        start_date="2026-01-01",
        end_date="2026-03-31",
        market_regimes=market_regimes
    )

    # 打印结果
    print("\n=== 回测结果 ===")
    perf = result["performance"]
    print(f"初始资金: ¥{perf['initial_capital']:,.0f}")
    print(f"最终资金: ¥{perf['final_capital']:,.0f}")
    print(f"总收益率: {perf['total_return']*100:.2f}%")
    print(f"年化收益: {perf['annualized_return']*100:.2f}%")
    print(f"最大回撤: {perf['max_drawdown']*100:.2f}%")
    print(f"交易次数: {perf['trade_count']}")
    print(f"平均现金比例: {perf['avg_cash_ratio']*100:.1f}%")