---
name: med-factor-strategy
description: 医药板块多因子量化选股策略 — 市场状态自适应（牛市进攻/震荡中性/熊市防守），适用于A股医药健康板块
triggers:
  - "医药策略信号"
  - "医药选股"
  - "pharma strategy"
  - "med factor"
  - "跑一次策略"
---

# 医药多因子量化选股策略

A股医药健康板块多因子选股 + 市场状态自适应策略。

## 核心逻辑

```
市场状态检测 → 因子权重调整 → 仓位控制 → 选股输出
```

### 三种模式

| 状态 | 持仓 | 仓位 | 调仓 | 因子侧重 |
|:---|:---:|:---:|:---:|:---|
| 🟢 牛市 | 4只 | 100% | 10日 | 强动量 + 突破 |
| 🟡 震荡 | 6只 | 85% | 10日 | 均衡配置 |
| 🔴 熊市 | 10只 | 50% | 20日 | 低波 + 反转防御 |

## 使用方法

### 实时信号
```bash
python3 generate_signal.py
python3 generate_signal.py --output json
```

### 回测
```bash
python3 backtest.py
python3 backtest.py --start 2024-01-01 --end 2026-04-30 --output json
```

## 配置

- `config/stock_pool.json` — 股票池（code + market）
- `config/regime_config.json` — 状态阈值 + 因子权重

## 自定义因子权重

编辑 `config/regime_config.json` 中的 `weights` 字段。

可用因子：
- `mom_10d/20d/40d/60d` — N日动量
- `rev_5d` — 5日反转
- `vol20/vol60` — 波动率
- `vt` — 量能趋势
- `ma5/ma20/ma60` — 均线偏离
- `bo` — 突破强度
- `tc` — 趋势一致性
- `dv` — 下行波动
- `rsi` — RSI

## 定时任务

配合 Hermes Agent cron 使用，每周一自动推送信号。

## 回测绩效（2024.03-2026.04）

| 指标 | 状态切换策略 | 等权基准 |
|:---|:---:|:---:|
| 年化收益 | 48.6% | 4.9% |
| 最大回撤 | 18.8% | 23.5% |
| Sharpe | 1.30 | 0.19 |
| Calmar | 2.59 | 0.21 |

## 免责声明

本策略仅供学习研究，不构成投资建议。市场有风险，投资需谨慎。
