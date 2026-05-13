#!/usr/bin/env python3
"""
模拟盘运行监控器
实时跟踪策略表现和风险控制
"""

import time
from datetime import datetime, timedelta
from test_enhanced_strategy import EnhancedStrategyBacktest


class PaperTradingMonitor:
    """模拟盘运行监控器"""

    def __init__(self, initial_capital: float = 1_000_000):
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.trade_history = []
        self.performance_metrics = {}

    def run_paper_trading(self, duration_days: int = 20):
        """运行模拟盘"""
        print(f"=== 模拟盘启动 ===")
        print(f"初始资金: ¥{self.initial_capital:,.0f}")
        print(f"运行周期: {duration_days}天\n")

        # 初始化策略
        backtest = EnhancedStrategyBacktest()
        symbols = ["600276", "300142", "000963", "600196", "600867"]

        # 模拟交易日循环
        start_date = datetime.now()
        for day in range(duration_days):
            trade_date = start_date + timedelta(days=day)
            date_str = trade_date.strftime("%Y-%m-%d")

            # 随机模拟市场状态（实际应由市场检测器提供）
            import random
            regimes = ["BULL", "NEUTRAL", "BEAR"]
            market_regime = random.choice(regimes)

            print(f"交易日: {date_str} [{market_regime}]")

            # 生成交易信号
            market_regimes = {date_str: market_regime}
            result = backtest.run_backtest(
                symbols=symbols,
                start_date=date_str,
                end_date=date_str,
                market_regimes=market_regimes
            )

            # 更新资金
            trade = result["trades"][0]
            self.current_capital = trade["capital_after"]
            self.trade_history.append({
                "date": date_str,
                "regime": market_regime,
                "capital": self.current_capital,
                "cash_ratio": trade["cash_ratio"]
            })

            # 显示当日结果
            print(f"  资金: ¥{self.current_capital:,.0f}")
            print(f"  现金: {trade['cash_ratio']*100:.1f}%")

            time.sleep(0.1)  # 模拟实时延迟

        # 计算最终绩效
        self._calculate_final_metrics()

    def _calculate_final_metrics(self):
        """计算最终绩效指标"""
        if not self.trade_history:
            return

        # 收益率
        total_return = (self.current_capital - self.initial_capital) / self.initial_capital

        # 平均现金比例
        avg_cash = sum(t["cash_ratio"] for t in self.trade_history) / len(self.trade_history)

        # 市场状态分布
        regime_counts = {}
        for trade in self.trade_history:
            regime = trade["regime"]
            regime_counts[regime] = regime_counts.get(regime, 0) + 1

        self.performance_metrics = {
            "total_return": total_return,
            "final_capital": self.current_capital,
            "avg_cash_ratio": avg_cash,
            "regime_distribution": regime_counts,
            "trade_count": len(self.trade_history)
        }

        # 打印总结
        print(f"\n=== 模拟盘总结 ===")
        print(f"总收益率: {total_return*100:.2f}%")
        print(f"最终资金: ¥{self.current_capital:,.0f}")
        print(f"平均现金: {avg_cash*100:.1f}%")
        print(f"交易次数: {len(self.trade_history)}")

        print(f"\n市场状态分布:")
        for regime, count in self.performance_metrics["regime_distribution"].items():
            print(f"  {regime}: {count}次 ({count/len(self.trade_history)*100:.1f}%)")


if __name__ == "__main__":
    monitor = PaperTradingMonitor(initial_capital=1_000_000)
    monitor.run_paper_trading(duration_days=20)