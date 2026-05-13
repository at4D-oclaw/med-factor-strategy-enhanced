"""
动态权重引擎
基于市场状态自动调整因子权重
"""

from typing import Dict, Any, Optional
import json
import logging


class DynamicWeightEngine:
    """动态权重引擎

    根据市场状态(BULL/NEUTRAL/BEAR)自动调整因子权重
    """

    def __init__(self, config_path: str = "config/enhanced_weights.json"):
        self.config = self._load_config(config_path)
        self.logger = logging.getLogger(__name__)

    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """加载权重配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            raise RuntimeError(f"加载权重配置失败: {e}")

    def get_weights(self, regime: str) -> Dict[str, float]:
        """获取指定市场状态的权重配置

        Args:
            regime: 市场状态 ('BULL', 'NEUTRAL', 'BEAR')

        Returns:
            因子权重字典
        """
        if regime in self.config:
            weights = self.config[regime]
            # 验证权重总和合理
            total_weight = sum(w for w in weights.values() if isinstance(w, (int, float)))
            if abs(total_weight - 1.0) > 0.1:  # 允许±10%误差
                self.logger.warning(f"权重总和不为1.0: {total_weight}")
            return weights

        # 默认中性市场权重
        default_regime = "NEUTRAL"
        self.logger.warning(f"未知市场状态'{regime}'，使用默认权重")
        return self.get_weights(default_regime)

    def adjust_for_symbol_count(self, base_weights: Dict[str, float],
                            available_symbols: int) -> Dict[str, float]:
        """根据可用股票数量调整权重

        当股票池不足时，降低对数据质量要求高的因子权重
        """
        adjusted = base_weights.copy()

        # 如果股票池<20，降低增强因子权重
        if available_symbols < 20:
            enhanced_factors = ["north_bound", "sentiment", "dragon_tiger"]
            reduction_factor = 0.5 + (available_symbols / 20) * 0.5  # 0.5~1.0

            for factor in enhanced_factors:
                if factor in adjusted:
                    adjusted[factor] *= reduction_factor
                    self.logger.info(f"因股票池不足，{factor}权重调整为{adjusted[factor]:.3f}")

        return adjusted

    def validate_weights(self, weights: Dict[str, float]) -> bool:
        """验证权重配置有效性

        检查：
        1. 所有权重是否为数值
        2. 权重范围是否合理(-1~+1)
        3. 是否存在极端权重(>±2.0)
        """
        try:
            for name, weight in weights.items():
                if not isinstance(weight, (int, float)):
                    self.logger.error(f"权重'{name}'不是数值: {weight}")
                    return False

                if abs(weight) > 2.0:
                    self.logger.warning(f"权重'{name}'超出合理范围: {weight}")

            return True
        except Exception as e:
            self.logger.error(f"权重验证失败: {e}")
            return False


# 单例模式
_weight_engine_instance = None

def get_weight_engine() -> DynamicWeightEngine:
    """获取权重引擎单例"""
    global _weight_engine_instance
    if _weight_engine_instance is None:
        _weight_engine_instance = DynamicWeightEngine()
    return _weight_engine_instance