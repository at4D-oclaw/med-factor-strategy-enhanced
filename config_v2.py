"""交易策略系统配置参数 V2 - 优化版"""

# 数据路径
import os
DATA_DIR_SH = os.getenv('DATA_DIR_SH', './data/SH')
DATA_DIR_SZ = os.getenv('DATA_DIR_SZ', './data/SZ')
OUTPUT_DIR = os.getenv('OUTPUT_DIR_V2', './output_v2')

# 回测参数
INITIAL_CAPITAL = 1_000_000
COMMISSION_RATE = 0.0015
SLIPPAGE_RATE = 0.001

# ── 仓位管理（更积极）──
POSITION_OPEN = 0.50     # 首仓50%（原30%）
POSITION_ADD = 0.20      # 加仓20%
POSITION_MAX = 0.90      # 最大仓位90%（原70%）
MAX_ADD_TIMES = 2

# ── 止损止盈 ──
STOP_LOSS_PCT = 0.08          # 固定止损8%
TRAILING_STOP_TRIGGER = 0.10  # 盈利10%后启动移动止盈
TRAILING_STOP_PCT = 0.05      # 移动止盈回撤5%

# ── 指标参数 ──
VOLUME_MA_PERIOD = 20
EMA_SHORT = 10           # 缩短短周期（原20）
EMA_LONG = 30            # 缩短长周期（原60）
EMA_MID = 20
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
RSI_PERIOD = 14
OBV_DIVERGENCE_WINDOW = 20
VOLATILITY_PERIOD = 20
CHIP_PERIOD = 60
BREAKOUT_WINDOW = 40     # 缩短突破窗口（原60）

# ── 入场阈值（放宽）──
TREND_PULLBACK_PCT = 0.05    # 回调容忍度5%（原3%）
VOLUME_RATIO_THRESHOLD = 1.2 # 放量阈值降低（原1.5）
RSI_OVERSOLD = 35             # RSI超卖（新增）
RSI_OVERBOUGHT = 70           # RSI超买（新增）
SIDEWAYS_VOL_THRESHOLD = 0.06 # 横盘波动率（放宽）

# ── 策略匹配 ──
STRATEGY_LOOKBACK = 120      # 策略匹配回看周期（原60）

# A股过滤
MIN_PRICE = 2.0
MIN_VOLUME_AVG = 5e5         # 降低成交量门槛（原1e6）
MIN_TRADING_DAYS = 120

# 验证股票
VALIDATION_STOCKS = {
    "SH": ["600519", "601318", "600036", "601899", "600276", "601012", "600809", "603259"],
    "SZ": ["000001", "000858", "002594", "300750", "300059", "002475", "300760", "002714"],
}

# ── 参数搜索空间 ──
PARAM_GRID = {
    "ema_short": [5, 10, 15],
    "ema_long": [20, 30, 40],
    "stop_loss": [0.06, 0.08, 0.10],
    "trailing_trigger": [0.08, 0.12, 0.15],
    "trailing_pct": [0.04, 0.06, 0.08],
    "position_open": [0.40, 0.50, 0.60],
    "pullback_pct": [0.03, 0.05, 0.07],
    "volume_ratio_threshold": [1.0, 1.2, 1.5],
}
