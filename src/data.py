"""
数据获取模块
支持从新浪财经获取A股日K线数据
"""

import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional

import requests

logger = logging.getLogger(__name__)

DEFAULT_CODES_PATH = os.path.join(
    os.path.dirname(__file__), "..", "config", "stock_pool.json"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://finance.sina.com.cn/",
}

SINA_KLINE_URL = (
    "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php"
    "/CN_MarketData.getKLineData"
)


def to_sina_symbol(code: str, market: str) -> str:
    """转换为新浪格式: sh600276 / sz000963"""
    return f"{'sh' if market == 'SH' else 'sz'}{code}"


def fetch_one(
    code: str, market: str, datalen: int = 600
) -> tuple[str, Optional[list[dict]]]:
    """获取单只股票日K线数据"""
    key = f"{code}.{market}"
    try:
        resp = requests.get(
            SINA_KLINE_URL,
            params={
                "symbol": to_sina_symbol(code, market),
                "scale": "240",
                "ma": "no",
                "datalen": str(datalen),
            },
            timeout=15,
            headers=HEADERS,
        )
        if resp.status_code != 200:
            logger.warning(f"HTTP {resp.status_code} for {key}")
            return key, None
        data = resp.json()
        if isinstance(data, list) and len(data) > 0:
            return key, data
    except requests.RequestException as e:
        logger.debug(f"Request failed for {key}: {e}")
    except (ValueError, KeyError) as e:
        logger.debug(f"Parse error for {key}: {e}")
    return key, None


def fetch_all(
    codes: list[list[str]],
    max_workers: int = 8,
    date_range: Optional[tuple[str, str]] = None,
) -> dict:
    """
    批量获取股票数据

    Args:
        codes: [[code, market], ...] 格式的股票列表
        max_workers: 并发线程数
        date_range: (start_date, end_date) 日期过滤，格式 "YYYY-MM-DD"

    Returns:
        {stock_key: {dates, close, high, volume, open, low}}
    """
    stocks = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(fetch_one, c, m): (c, m) for c, m in codes
        }
        for future in as_completed(futures):
            key, data = future.result()
            if data is None:
                continue

            # 日期过滤
            if date_range:
                start, end = date_range
                data = [d for d in data if start <= d["day"] <= end]

            if not data:
                continue

            stocks[key] = {
                "dates": [k["day"] for k in data],
                "close": [float(k["close"]) for k in data],
                "open": [float(k["open"]) for k in data],
                "high": [float(k["high"]) for k in data],
                "low": [float(k["low"]) for k in data],
                "volume": [float(k["volume"]) for k in data],
            }

    return stocks


def load_stock_pool(path: str = DEFAULT_CODES_PATH) -> list[list[str]]:
    """从配置文件加载股票池"""
    with open(path) as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"股票池格式错误: 期望 list, 得到 {type(data).__name__}")
    for i, item in enumerate(data):
        if not isinstance(item, list) or len(item) != 2:
            raise ValueError(f"股票池第 {i} 项格式错误: 期望 [code, market], 得到 {item}")
    return data


def build_date_index(stocks: dict) -> dict:
    """构建 {stock_key: {date: index}} 映射"""
    date_idx = {}
    for key, s in stocks.items():
        date_idx[key] = {d: i for i, d in enumerate(s["dates"])}
    return date_idx


def get_trading_dates(stocks: dict) -> list[str]:
    """获取所有交易日（排序去重）"""
    return sorted(set(d for s in stocks.values() for d in s["dates"]))
