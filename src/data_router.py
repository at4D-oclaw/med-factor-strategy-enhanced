"""
数据路由层 - 智能选择数据源
实现基础行情(新浪)与增强数据(a-stock)的智能路由
"""

from typing import Dict, Any, Optional, List
import json
import logging
import time
from pathlib import Path

from .a_stock_api import AStockAPI
from .sina_api import SinaAPI  # 原新浪接口
from .symbol_selector import Top20Selector


class DataRouter:
    """智能数据路由管理器"""

    def __init__(self, config_path: str = "config/enhanced_config.json"):
        self.config = self._load_config(config_path)
        self.sina_api = SinaAPI()
        self.astock_api = AStockAPI()
        self.symbol_selector = Top20Selector(self)
        self.logger = logging.getLogger(__name__)
        self.top20_symbols = []  # 缓存Top20股票
        self.last_top20_update = 0

    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            raise RuntimeError(f"加载配置文件失败: {e}")

    def get_data(self, symbol: str, data_type: str) -> Dict[str, Any]:
        """智能路由数据请求

        Args:
            symbol: 股票代码(如: 600276)
            data_type: 数据类型(realtime/north_bound/sentiment/dragon_tiger)

        Returns:
            数据字典，失败时返回空dict
        """
        try:
            if data_type == "realtime":
                # 基础行情走新浪API
                return self._get_sina_data(symbol)
            elif data_type in self.config["data_sources"]["enhanced"]:
                # 增强数据走a-stock
                return self._get_astock_data(symbol, data_type)
            else:
                self.logger.warning(f"未知数据类型: {data_type}")
                return {}

        except Exception as e:
            self.logger.error(f"获取{symbol}的{data_type}数据失败: {e}")
            return {}

    def _get_sina_data(self, symbol: str) -> Dict[str, Any]:
        """获取新浪基础行情"""
        try:
            return self.sina_api.get_realtime_quote(symbol)
        except Exception as e:
            self.logger.error(f"新浪API获取{symbol}失败: {e}")
            return {}

    def _get_astock_data(self, symbol: str, data_type: str) -> Dict[str, Any]:
        """获取a-stock增强数据"""
        try:
            method_name = f"get_{data_type}"
            if hasattr(self.astock_api, method_name):
                method = getattr(self.astock_api, method_name)
                return {data_type: method(symbol)}
            else:
                self.logger.warning(f"a-stock不支持的数据类型: {data_type}")
                return {}
        except Exception as e:
            self.logger.error(f"a-stock获取{symbol}的{data_type}失败: {e}")
            return {}

    def _update_top20_symbols(self, all_symbols: List[str]):
        """更新Top20股票缓存"""
        current_time = time.time()
        refresh_interval = self.config.get("symbol_selection", {}).get("refresh_interval", 3600)

        if (current_time - self.last_top20_update > refresh_interval or
            not self.top20_symbols):
            self.top20_symbols = self.symbol_selector.select_combined(all_symbols)
            self.last_top20_update = current_time
            self.logger.info(f"更新Top20股票: {self.top20_symbols}")

    def batch_get_enhanced(self, symbols: list, data_types: list) -> Dict[str, Dict[str, Any]]:
        """批量获取增强数据（仅Top20股票）"""
        results = {}

        # 动态获取Top20股票
        self._update_top20_symbols(symbols)

        # 仅对Top20股票获取增强数据
        for symbol in self.top20_symbols:
            if symbol not in symbols:  # 只处理请求的股票
                continue

            symbol_data = {}
            for data_type in data_types:
                data = self.get_data(symbol, data_type)
                if data:
                    symbol_data.update(data)
            if symbol_data:
                results[symbol] = symbol_data

        return results

    def get_top20_symbols(self) -> List[str]:
        """获取当前Top20股票列表"""
        return self.top20_symbols.copy()


# 单例模式
router_instance = None

def get_data_router() -> DataRouter:
    """获取数据路由单例"""
    global router_instance
    if router_instance is None:
        router_instance = DataRouter()
    return router_instance