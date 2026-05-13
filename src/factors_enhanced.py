"""
增强因子模块
实现北向资金、研报情绪、龙虎榜三大增强因子
"""

from typing import Dict, Any, Optional
import logging
from .data_router import get_data_router


class NorthBoundFactor:
    """北向资金因子

    衡量外资对个股的偏好程度，北向资金持续流入通常预示上涨趋势
    因子值范围: [-3.0, +3.0] (Z-score标准化)
    """

    def __init__(self):
        self.router = get_data_router()
        self.name = "north_bound"
        self.logger = logging.getLogger(__name__)

        # 历史统计参数（基于医药板块2024-2026数据）
        self.historical_mean = 1000.0  # 均值(万元)
        self.historical_std = 500.0    # 标准差

    def calculate(self, symbol: str, window: int = 20) -> float:
        """计算北向资金因子值

        Args:
            symbol: 股票代码
            window: 计算窗口(天)

        Returns:
            标准化后的因子值，异常时返回0.0
        """
        try:
            # 获取北向资金净流入数据
            flow_data = self.router.get_data(symbol, "north_bound")
            flow = flow_data.get("north_bound", 0.0)

            # Z-score标准化
            if self.historical_std > 0:
                z_score = (flow - self.historical_mean) / self.historical_std
                # 限制在合理范围
                return max(min(z_score, 3.0), -3.0)
            return 0.0

        except Exception as e:
            self.logger.error(f"北向资金因子计算失败({symbol}): {e}")
            return 0.0


class SentimentFactor:
    """研报情绪因子

    基于分析师研报情绪评分，反映专业机构对个股的看法
    因子值范围: [0.0, 1.0] (0=悲观, 1=乐观)
    """

    def __init__(self):
        self.router = get_data_router()
        self.name = "sentiment"
        self.logger = logging.getLogger(__name__)

    def calculate(self, symbol: str) -> float:
        """计算研报情绪因子值

        Args:
            symbol: 股票代码

        Returns:
            标准化情绪评分，异常时返回0.5(中性)
        """
        try:
            # 获取情绪评分(-1~+1)
            sentiment_data = self.router.get_data(symbol, "sentiment")
            raw_score = sentiment_data.get("sentiment", 0.0)

            # 映射到0~1区间
            normalized = (raw_score + 1.0) / 2.0
            return max(min(normalized, 1.0), 0.0)

        except Exception as e:
            self.logger.error(f"研报情绪因子计算失败({symbol}): {e}")
            return 0.5  # 中性默认值


class DragonTigerFactor:
    """龙虎榜因子

    基于龙虎榜机构净买入数据，反映主力资金动向
    因子值范围: [-1.0, +2.0] (负值=机构卖出，正值=机构买入)
    """

    def __init__(self):
        self.router = get_data_router()
        self.name = "dragon_tiger"
        self.logger = logging.getLogger(__name__)

    def calculate(self, symbol: str) -> float:
        """计算龙虎榜因子值

        Args:
            symbol: 股票代码

        Returns:
            机构净买入评分，异常时返回0.0
        """
        try:
            # 获取机构净买入额(万元)
            tiger_data = self.router.get_data(symbol, "dragon_tiger")
            net_buy = tiger_data.get("dragon_tiger", 0.0)

            # 非线性映射
            if net_buy > 0:
                # 机构买入：正反馈，上限2.0
                return min(net_buy / 1000.0, 2.0)
            else:
                # 机构卖出：负反馈，下限-1.0
                return max(net_buy / 500.0, -1.0)

        except Exception as e:
            self.logger.error(f"龙虎榜因子计算失败({symbol}): {e}")
            return 0.0


# 因子工厂函数
def create_enhanced_factors() -> list:
    """创建所有增强因子实例"""
    return [
        NorthBoundFactor(),
        SentimentFactor(),
        DragonTigerFactor()
    ]