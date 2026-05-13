"""
Top20股票选择器
基于市值、流动性、策略相关性等多维度筛选
"""

from typing import Dict, List, Any
import logging


class Top20Selector:
    """Top20股票选择器"""

    def __init__(self, data_router):
        self.router = data_router
        self.logger = logging.getLogger(__name__)

        # 医药板块核心股票池（预定义）
        self.core_universe = [
            "600276", "300142", "000963", "600196", "600867",
            "600436", "000538", "600085", "000999", "601607",
            "002603", "600535", "600329", "000423", "300003",
            "002007", "600161", "002038", "300357", "300146",
            "603259", "300760", "002317", "600976", "002287"
        ]

    def select_by_market_cap(self, symbols: List[str], top_n: int = 20) -> List[str]:
        """按市值筛选TopN股票"""
        market_caps = {}

        for symbol in symbols:
            try:
                # 获取实时行情数据
                quote = self.router.get_data(symbol, "realtime")
                if quote and 'price' in quote:
                    # 模拟市值计算（实际应使用总股本数据）
                    # 这里用价格作为代理变量，价格越高通常市值越大
                    market_caps[symbol] = quote['price']
                else:
                    market_caps[symbol] = 0
            except Exception as e:
                self.logger.warning(f"获取{symbol}市值数据失败: {e}")
                market_caps[symbol] = 0

        # 按市值排序取TopN
        sorted_symbols = sorted(market_caps.items(),
                              key=lambda x: x[1], reverse=True)
        return [x[0] for x in sorted_symbols[:top_n]]

    def select_by_liquidity(self, symbols: List[str], top_n: int = 20) -> List[str]:
        """按流动性筛选TopN股票"""
        liquidity_scores = {}
        threshold = 5000  # 成交额阈值5000万元

        for symbol in symbols:
            try:
                quote = self.router.get_data(symbol, "realtime")
                if quote and 'amount' in quote:
                    # 成交额（元）转换为万元
                    turnover_wan = quote['amount'] / 10000
                    liquidity_scores[symbol] = turnover_wan
                else:
                    liquidity_scores[symbol] = 0
            except Exception as e:
                self.logger.warning(f"获取{symbol}流动性数据失败: {e}")
                liquidity_scores[symbol] = 0

        # 过滤成交额低于阈值的股票
        filtered = {k: v for k, v in liquidity_scores.items()
                   if v >= threshold}

        # 按流动性排序取TopN
        sorted_symbols = sorted(filtered.items(),
                              key=lambda x: x[1], reverse=True)
        return [x[0] for x in sorted_symbols[:top_n]]

    def _get_strategy_relevance(self, symbol: str) -> bool:
        """检查策略相关性（近30日是否有信号）"""
        # 实际实现应查询策略信号历史
        # 这里用预定义的核心股票作为代理
        recent_active_symbols = {
            "600276", "300142", "000963", "600196", "600867",
            "600436", "000538", "600085", "000999", "601607"
        }
        return symbol in recent_active_symbols

    def select_combined(self, symbols: List[str]) -> List[str]:
        """综合筛选Top20股票

        筛选逻辑：
        1. 流动性过滤：成交额>5000万元
        2. 市值排序：取市值大的股票
        3. 策略相关性：优先保留近期有信号的股票
        """
        # 第一阶段：流动性过滤
        liquid_symbols = self.select_by_liquidity(symbols, 40)
        self.logger.info(f"流动性筛选后剩余{len(liquid_symbols)}只股票")

        # 第二阶段：市值排序
        cap_symbols = self.select_by_market_cap(liquid_symbols, 30)
        self.logger.info(f"市值排序后剩余{len(cap_symbols)}只股票")

        # 第三阶段：策略相关性优化
        final_selection = []
        strategy_relevant = []
        others = []

        for symbol in cap_symbols:
            if self._get_strategy_relevance(symbol):
                strategy_relevant.append(symbol)
            else:
                others.append(symbol)

        # 优先添加策略相关股票
        final_selection.extend(strategy_relevant[:15])

        # 补充其他优质股票至20只
        remaining_slots = 20 - len(final_selection)
        if remaining_slots > 0:
            final_selection.extend(others[:remaining_slots])

        # 如果仍不足20只，从核心股票池补充
        if len(final_selection) < 20:
            remaining = [s for s in self.core_universe
                        if s not in final_selection and s in symbols]
            final_selection.extend(remaining[:20-len(final_selection)])

        self.logger.info(f"最终Top20选择: {final_selection}")
        return final_selection[:20]

    def get_selection_stats(self, symbols: List[str]) -> Dict[str, Any]:
        """获取筛选统计信息"""
        liquid_count = len(self.select_by_liquidity(symbols, 999))
        cap_count = len(self.select_by_market_cap(symbols, 999))

        return {
            "total_symbols": len(symbols),
            "liquid_symbols": liquid_count,
            "large_cap_symbols": cap_count,
            "core_universe_size": len(self.core_universe),
            "liquidity_ratio": liquid_count / len(symbols),
            "large_cap_ratio": cap_count / len(symbols)
        }