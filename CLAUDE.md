# 交易策略项目 - 上下文摘要

## 项目概述
基于沪深两市日线OHLCV数据的量化交易策略系统，目标年化20%+。

## 数据源
- **位置**: `/mnt/d/db/SH/` (上交所 24,953只) + `/mnt/d/db/SZ/` (深交所 22,717只)
- **格式**: CSV, 字段: timetag, open, high, low, close, volumn, amount
- **时间**: 从2022年底开始的日线数据

## 策略演进历史

### V1 (原始版本)
- 三种策略: 机构吸筹突破、趋势跟随、筹码突破
- 入场条件: 3-4个条件同时满足（极罕见）
- 全量回测: 47,670只中仅301只有信号，年化>20%仅1只
- **核心瓶颈**: 入场过严、出场太早、无移动止盈

### V2 (中间优化)
- 尝放宽入场条件，但信号仍然太少（500只中仅4只触发）
- 结论: 需要根本性重构

### V3 (评分制重构) ✅ 最终版本
- **核心改进**: 评分制入场 + 移动止盈
- 10个维度独立评分，总分>=2.0即入场
- 评分维度: EMA多头、站上MA60、MACD多头/金叉、RSI回升、放量、大单、OBV趋势、回调均线、突破新高、筹码突破
- 移动止盈: 盈利>20%后启动，从最高点回撤7%止盈

#### V3 全量回测结果
| 指标 | V1 | V3 | 提升 |
|------|-----|-----|------|
| 有效股票数 | 301 | **12,746** | 42x |
| 年化>20%股票 | 1只 | **303只** | 303x |
| 年化>10%股票 | ~50只 | **1,111只** | 22x |

#### V3 最优参数 (`best_params_v3.json`)
```json
{
  "ema_short": 10,
  "ema_long": 20,
  "stop_loss": 0.06,
  "trailing_trigger": 0.20,
  "trailing_pct": 0.07,
  "position_open": 0.60,
  "entry_threshold": 2.0,
  "max_add_times": 2,
  "chip_period": 60,
  "rsi_period": 14,
  "rsi_oversold": 35,
  "rsi_overbought": 75
}
```

## 输出文件位置
- 全量结果: `/home/at4d/trading_strategy/output/full_summary/performance_summary.csv`
- 年化>20%: `/home/at4d/trading_strategy/output/target_20pct/`
- Top50: (在 full_summary 中按年化排序取前50)
- 最优参数: `/home/at4d/trading_strategy/best_params_v3.json`
- 已复制到: `D:\db\SH\trading_results\`

## 关键代码文件
- `strategies_v3.py` - V3策略核心（评分制信号生成）
- `backtest_v2.py` - 回测引擎
- `data_loader.py` - 数据加载
- `config.py` - 配置（DATA_DIR_SH, DATA_DIR_SZ）
- `report.py` - 报告生成
- `run_full_v3.py` - V3全量回测脚本
- `best_params_v3.json` - V3最优参数

## 待办/可优化方向
1. 为303只年化>20%的股票生成详细信号图表
2. 参数敏感性分析（哪些参数对收益影响最大）
3. 增加更多评分维度
4. 分市场（SH/SZ）分别优化参数
5. 加入大盘择时（熊市减仓）
