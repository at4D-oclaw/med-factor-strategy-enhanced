"""数据加载与清洗模块"""

import os
import pandas as pd
import numpy as np
from config import DATA_DIR_SH, DATA_DIR_SZ, MIN_PRICE, MIN_VOLUME_AVG, MIN_TRADING_DAYS


def load_stock_data(code: str, market: str = "SH") -> pd.DataFrame | None:
    """加载单只股票数据"""
    data_dir = DATA_DIR_SH if market == "SH" else DATA_DIR_SZ
    filepath = os.path.join(data_dir, f"price_{code}.csv")
    if not os.path.exists(filepath):
        return None
    df = pd.read_csv(filepath)
    df.columns = [c.strip().lower() for c in df.columns]
    # 兼容列名
    rename_map = {"timetag": "date", "volumn": "volume"}
    df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns}, inplace=True)
    if "date" not in df.columns or "close" not in df.columns:
        return None
    df["date"] = pd.to_datetime(df["date"].astype(str), format="%Y%m%d")
    for col in ["open", "high", "low", "close", "volume", "amount"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df.dropna(subset=["close"], inplace=True)
    df.sort_values("date", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def filter_stock(df: pd.DataFrame) -> bool:
    """过滤不符合条件的股票"""
    if len(df) < MIN_TRADING_DAYS:
        return False
    if df["close"].iloc[-1] < MIN_PRICE:
        return False
    if "volume" in df.columns:
        avg_vol = df["volume"].tail(60).mean()
        if avg_vol < MIN_VOLUME_AVG:
            return False
    return True


def get_stock_list(market: str) -> list[str]:
    """获取某市场所有股票代码"""
    data_dir = DATA_DIR_SH if market == "SH" else DATA_DIR_SZ
    codes = []
    for f in os.listdir(data_dir):
        if f.startswith("price_") and f.endswith(".csv"):
            code = f.replace("price_", "").replace(".csv", "")
            codes.append(code)
    return sorted(codes)


def load_and_filter(market: str, codes: list[str] | None = None) -> dict[str, pd.DataFrame]:
    """加载并过滤股票数据，返回 {code: DataFrame}"""
    if codes is None:
        codes = get_stock_list(market)
    result = {}
    for code in codes:
        df = load_stock_data(code, market)
        if df is not None and filter_stock(df):
            result[code] = df
    return result
