"""
核心策略引擎
多因子选股 + 市场状态自适应 + 动态仓位
"""

import json
import os
import statistics
from typing import Optional

from .factors import compute_all, zscore
from .regime import MarketRegime


def load_config(path: Optional[str] = None) -> dict:
    """
    从 JSON 配置文件加载策略参数

    Returns:
        {"thresholds": {...}, "modes": {"BULL": {...}, "NEUTRAL": {...}, "BEAR": {...}}}
    """
    if path is None:
        path = os.path.join(
            os.path.dirname(__file__), "..", "config", "regime_config.json"
        )
    path = os.path.abspath(path)
    if not os.path.exists(path):
        return {"thresholds": {}, "modes": {}}
    with open(path) as f:
        return json.load(f)

# ---------- 三模式配置 ----------

# 尝试从配置文件加载，失败则用内置默认值
def _build_default_configs() -> dict:
    cfg = load_config()
    modes = cfg.get("modes", {})
    result = {}
    for regime, defaults in _BUILTIN_CONFIGS.items():
        key = regime if isinstance(regime, str) else regime.value
        if key in modes:
            merged = {**defaults, **modes[key]}
            # 深度合并 weights
            if "weights" in modes[key]:
                merged["weights"] = {**defaults["weights"], **modes[key]["weights"]}
            result[regime] = merged
        else:
            result[regime] = defaults
    return result


_BUILTIN_CONFIGS = {
    MarketRegime.BULL: {
        "top_n": 4,
        "invest_pct": 1.0,
        "rebal_freq": 10,
        "weights": {
            "mom_10d": 0.25,
            "mom_20d": 0.25,
            "ma5": 0.15,
            "vt": 0.15,
            "bo": 0.15,
            "tc": 0.05,
        },
    },
    MarketRegime.NEUTRAL: {
        "top_n": 6,
        "invest_pct": 0.85,
        "rebal_freq": 10,
        "weights": {
            "mom_20d": 0.20,
            "mom_40d": 0.15,
            "ma5": 0.08,
            "ma20": 0.08,
            "bo": 0.10,
            "vt": 0.08,
            "tc": 0.10,
            "rev_5d": -0.05,
            "dv": -0.08,
            "vol20": -0.08,
        },
    },
    MarketRegime.BEAR: {
        "top_n": 10,
        "invest_pct": 0.50,
        "rebal_freq": 20,
        "weights": {
            "mom_60d": 0.08,
            "vol20": -0.25,
            "dv": -0.22,
            "rev_5d": -0.12,
            "rsi": -0.08,
            "ma60": 0.10,
            "tc": 0.12,
            "ma20": 0.07,
        },
    },
}

DEFAULT_CONFIGS = _build_default_configs()


def select_stocks(
    stocks: dict,
    date_idx: dict,
    date: str,
    top_n: int,
    weights: dict[str, float],
) -> list[tuple[str, float, dict]]:
    """
    多因子选股

    Args:
        stocks: 股票数据
        date_idx: 日期索引
        date: 目标日期
        top_n: 选股数量
        weights: 因子权重

    Returns:
        [(stock_key, composite_score, factor_values), ...]
    """
    # 1. 计算所有股票的因子
    all_factors = {}
    for key in stocks:
        if date not in date_idx.get(key, {}):
            continue
        idx = date_idx[key][date]
        c = stocks[key]["close"][: idx + 1]
        v = stocks[key]["volume"][: idx + 1]
        h = stocks[key]["high"][: idx + 1]
        factors = compute_all(c, v, h)
        if factors:
            all_factors[key] = factors

    # 2. 对每个因子做 Z-score 标准化
    factor_zscores = {}
    for fname in weights:
        raw = {k: v.get(fname) for k, v in all_factors.items()}
        factor_zscores[fname] = zscore(raw)

    # 3. 加权计算综合得分
    scores = {}
    for stock in all_factors:
        composite = 0
        for fname, w in weights.items():
            if stock in factor_zscores.get(fname, {}):
                composite += w * factor_zscores[fname][stock]
        scores[stock] = composite

    # 4. 排序选取 Top-N
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_n]

    return [(stock, score, all_factors.get(stock, {})) for stock, score in ranked]


def calc_daily_return(
    portfolio: dict[str, float],
    stocks: dict,
    date_idx: dict,
    date: str,
    prev_date: str,
    invest_pct: float = 1.0,
) -> float:
    """
    计算组合单日收益

    Args:
        portfolio: {stock: weight}
        invest_pct: 仓位比例（0~1），剩余为现金

    Returns:
        日收益率
    """
    stock_ret = 0.0
    for stock, weight in portfolio.items():
        if date in date_idx.get(stock, {}) and prev_date in date_idx.get(stock, {}):
            p1 = stocks[stock]["close"][date_idx[stock][date]]
            p0 = stocks[stock]["close"][date_idx[stock][prev_date]]
            stock_ret += weight * (p1 / p0 - 1)

    return invest_pct * stock_ret


def run_backtest(
    stocks: dict,
    date_idx: dict,
    trade_dates: list[str],
    regime_tracker,
    configs: Optional[dict] = None,
    smooth_transition: bool = True,
) -> dict:
    """
    运行完整回测

    Args:
        stocks: 股票数据
        date_idx: 日期索引
        trade_dates: 交易日列表
        regime_tracker: RegimeTracker 实例
        configs: 自定义配置（默认使用 DEFAULT_CONFIGS）
        smooth_transition: 是否平滑仓位过渡

    Returns:
        {nav, dates, daily_returns, regime_log, regime_series}
    """
    configs = configs or DEFAULT_CONFIGS

    portfolio = {}
    nav = [1.0]
    daily_returns = []
    invest_pct = 1.0
    last_rebal = 0

    for i, date in enumerate(trade_dates):
        # 更新市场状态
        regime = regime_tracker.update(stocks, date_idx, date)
        cfg = configs[regime]

        # 仓位平滑过渡
        target_pct = cfg["invest_pct"]
        if smooth_transition:
            invest_pct = invest_pct * 0.8 + target_pct * 0.2
        else:
            invest_pct = target_pct

        # 判断是否调仓
        days_since = i - last_rebal
        if days_since >= cfg["rebal_freq"] or i == 0:
            selected = select_stocks(
                stocks, date_idx, date, cfg["top_n"], cfg["weights"]
            )
            if selected:
                n = len(selected)
                portfolio = {s: 1.0 / n for s, _, _ in selected}
                last_rebal = i

        if i == 0:
            continue

        prev = trade_dates[i - 1]
        dr = calc_daily_return(portfolio, stocks, date_idx, date, prev, invest_pct)
        nav.append(nav[-1] * (1 + dr))
        daily_returns.append(dr)

    return {
        "nav": nav,
        "dates": trade_dates,
        "daily_returns": daily_returns,
        "regime_log": regime_tracker.history,
        "regime_series": [],  # 可扩展
    }


def calc_metrics(nav: list[float], daily_returns: list[float]) -> dict:
    """计算策略绩效指标"""
    total = nav[-1] / nav[0] - 1
    years = len(nav) / 252
    ann = (1 + total) ** (1 / years) - 1 if years > 0 else 0

    rf_daily = 0.03 / 252
    excess = [r - rf_daily for r in daily_returns]
    mean_excess = sum(excess) / len(excess) if excess else 0
    std_excess = statistics.stdev(excess) if len(excess) > 1 else 1
    sharpe = mean_excess / std_excess * (252 ** 0.5) if std_excess > 0 else 0

    peak = nav[0]
    max_dd = 0
    for v in nav:
        if v > peak:
            peak = v
        dd = (peak - v) / peak
        if dd > max_dd:
            max_dd = dd

    calmar = ann / max_dd if max_dd > 0 else 0
    vol = statistics.stdev(daily_returns) * (252 ** 0.5) if daily_returns else 0
    win = sum(1 for r in daily_returns if r > 0) / len(daily_returns) if daily_returns else 0

    return {
        "annual_return": ann,
        "total_return": total,
        "sharpe": sharpe,
        "max_drawdown": max_dd,
        "calmar": calmar,
        "volatility": vol,
        "win_rate": win,
    }
