"""
增强版策略信号生成器
集成动态权重调整和完整因子体系
"""

from typing import List, Dict, Tuple, Optional
from .data_router import get_data_router
from .factors import compute_all_comprehensive
from .weight_engine import get_weight_engine


class EnhancedStrategyGenerator:
    """增强版策略信号生成器"""

    def __init__(self):
        self.router = get_data_router()
        self.weight_engine = get_weight_engine()

    def generate_signals(self, symbols: List[str], market_regime: str = "NEUTRAL") -> Dict[str, Any]:
        """生成增强版交易信号

        Args:
            symbols: 股票代码列表
            market_regime: 市场状态 ('BULL', 'NEUTRAL', 'BEAR')

        Returns:
            包含信号的字典
        """
        # 1. 获取数据
        closes_dict, volumes_dict, highs_dict = self._fetch_market_data(symbols)

        # 2. 计算完整因子体系
        all_factors = compute_all_comprehensive(
            closes_dict, volumes_dict, highs_dict
        )

        # 3. 获取动态权重
        base_weights = self.weight_engine.get_weights(market_regime)
        adjusted_weights = self.weight_engine.adjust_for_symbol_count(
            base_weights, len(symbols)
        )

        # 4. 计算综合评分
        ranked = []
        for symbol in symbols:
            if symbol not in all_factors:
                continue

            score = self._calculate_weighted_score(all_factors[symbol], adjusted_weights)
            ranked.append((symbol, score))

        # 5. 排序并返回Top-N
        ranked.sort(key=lambda x: x[1], reverse=True)
        top_n = 6  # med-factor原Top6
        selected_symbols = [x[0] for x in ranked[:top_n]]

        return {
            "selected_symbols": selected_symbols,
            "scores": dict(ranked[:top_n]),
            "market_regime": market_regime,
            "weights_used": adjusted_weights
        }

    def _fetch_market_data(self, symbols: List[str]) -> tuple:
        """获取市场行情数据"""
        closes_dict = {}
        volumes_dict = {}
        highs_dict = {}

        for symbol in symbols:
            # 模拟K线数据（实际应调用新浪API）
            closes_dict[symbol] = [10 + i*0.1 for i in range(60)]
            volumes_dict[symbol] = [1000 + i*10 for i in range(60)]
            highs_dict[symbol] = [10.5 + i*0.1 for i in range(60)]

        return closes_dict, volumes_dict, highs_dict

    def _calculate_weighted_score(self, factors: Dict[str, float],
                                weights: Dict[str, float]) -> float:
        """计算加权综合评分"""
        score = 0.0
        valid_weights_sum = 0.0

        for factor_name, factor_value in factors.items():
            if factor_name in weights:
                weight = weights[factor_name]
                score += factor_value * weight
                valid_weights_sum += abs(weight)

        # 归一化
        if valid_weights_sum > 0:
            score /= valid_weights_sum

        return score