"""交易策略系统配置参数"""

# 数据路径
import os
DATA_DIR_SH = os.getenv('DATA_DIR_SH', './data/SH')
DATA_DIR_SZ = os.getenv('DATA_DIR_SZ', './data/SZ')
OUTPUT_DIR = os.getenv('OUTPUT_DIR', './output')

# 回测参数
INITIAL_CAPITAL = 1_000_000  # 初始资金100万
COMMISSION_RATE = 0.0015     # 手续费0.15%
SLIPPAGE_RATE = 0.001        # 滑点0.1%
STOP_LOSS_PCT = 0.08         # 止损8%

# 仓位管理
POSITION_OPEN = 0.30    # 建仓30%
POSITION_ADD = 0.20     # 加仓20%
POSITION_MAX = 0.70     # 最大仓位70%
MAX_ADD_TIMES = 2       # 最多加仓2次

# 指标参数
VOLUME_MA_PERIOD = 20    # 量比均线周期
PRICE_MA_SHORT = 20      # 短期均线
PRICE_MA_LONG = 60       # 长期均线
EMA_SHORT = 20
EMA_LONG = 60
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
OBV_DIVERGENCE_WINDOW = 20  # 背离检测窗口
VOLATILITY_PERIOD = 20      # 波动率计算周期
VOLUME_RATIO_THRESHOLD = 1.5  # 放量阈值
LARGE_ORDER_THRESHOLD = 2.0   # 大单异常阈值
CHIP_PERIOD = 60              # 筹码计算周期
BIAS_THRESHOLD = 0.20         # 乖离率阈值
BREAKOUT_WINDOW = 60          # 突破检测窗口

# 策略匹配参数
SIDEWAYS_VOL_THRESHOLD = 0.05  # 横盘波动率阈值5%

# 验证股票列表
VALIDATION_STOCKS = {
    "SH": [
        "600519",  # 贵州茅台
        "601318",  # 中国平安
        "600036",  # 招商银行
        "601899",  # 紫金矿业
        "600276",  # 恒瑞医药
        "601012",  # 隆基绿能
        "600809",  # 山西汾酒
        "603259",  # 药明康德
    ],
    "SZ": [
        "000001",  # 平安银行
        "000858",  # 五粮液
        "002594",  # 比亚迪
        "300750",  # 宁德时代
        "300059",  # 东方财富
        "002475",  # 立讯精密
        "300760",  # 迈瑞医疗
        "002714",  # 牧原股份
    ],
}

# A股过滤条件
MIN_PRICE = 2.0          # 最低价格（排除低价股）
MIN_VOLUME_AVG = 1e6     # 最低日均成交量
MIN_TRADING_DAYS = 120   # 最少交易天数
