# 📊 med-factor-strategy

**A股医药健康板块多因子量化选股策略**

> 市场状态自适应 · 牛市进攻 · 震荡中性 · 熊市防守

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)

---

## ✨ 特性

- **15个量化因子** — 动量、波动率、趋势、技术指标全覆盖
- **三模式自动切换** — 基于市场宽度+趋势检测，无需人工判断
- **动态仓位控制** — 牛市满仓、中性85%、熊市半仓，平滑过渡
- **零外部依赖** — 仅需 `requests`，数据来自新浪财经公开API
- **即插即用** — 一行命令获取信号，支持 JSON 输出对接其他系统

---

## 📈 回测绩效

**回测区间：** 2024.03 — 2026.04（约26个月，96只A股医药股）

| 指标 | 状态切换策略 | 等权基准 | 提升 |
|:---|:---:|:---:|:---:|
| **年化收益** | **48.6%** | 4.9% | +43.7% |
| **总收益** | **128.2%** | 10.4% | +117.8% |
| **最大回撤** | **18.8%** | 23.5% | ↓19.8% |
| **Sharpe** | **1.30** | 0.19 | +1.11 |
| **Calmar** | **2.59** | 0.21 | +2.38 |

### 防守效果验证

| 时段 | 环境 | 本策略 | 静态策略 | 效果 |
|:---|:---|:---:|:---:|:---:|
| 2024-05~08 | 持续阴跌 | -11.7% | -23.1% | ✅ 回撤减半 |
| 2024-11~12 | 政策退潮 | -3.5% | -6.5% | ✅ 减损46% |
| 2025-12 | 年末回调 | -4.6% | -19.6% | ✅ 减损77% |

---

## 🚀 快速开始

### 安装

```bash
git clone https://github.com/YOUR_USERNAME/med-factor-strategy.git
cd med-factor-strategy
pip install -r requirements.txt
```

### 获取今日信号

```bash
python3 generate_signal.py
```

输出示例：
```
📊 医药多因子策略信号
📅 2026-05-12

市场状态: 🟡震荡中性
宽度: 41% | 趋势: -1.6%
建议仓位: 85%

推荐持仓 (6只):
  1. 002693.SZ ¥10.56 | 10d:+22.6% 20d:+31.7% RSI:76
  2. 300142.SZ ¥15.55 | 10d:+30.2% 20d:+23.6% RSI:77
  3. 300267.SZ ¥4.84  | 10d:+13.3% 20d:+24.1% RSI:69
  ...
```

### JSON 输出（对接程序）

```bash
python3 generate_signal.py --output json
```

### 运行回测

```bash
python3 backtest.py
python3 backtest.py --start 2024-01-01 --end 2026-04-30 --output json
```

---

## 🧠 策略架构

```
┌──────────────────────────────────────────┐
│         市场状态检测模块                   │
│  宽度(均线上方占比) + 趋势(20日涨跌)       │
│  + 滞后确认(3天) → 防止频繁切换            │
└────────────┬─────────────────────────────┘
             │
     ┌───────┼───────┐
     ▼       ▼       ▼
 🟢 进攻   🟡 中性   🔴 防守
  4只      6只      10只
  满仓     85%      50%
  动量     均衡     低波
     │       │       │
     └───────┼───────┘
             ▼
     多因子选股引擎
  Z-score标准化 → 加权排序 → Top-N
```

### 市场状态检测

| 状态 | 条件 | 确认 |
|:---|:---|:---:|
| 🟢 牛市 | 宽度 > 55% 且 趋势 > +5% | 3天 |
| 🔴 熊市 | 宽度 < 35% 且 趋势 < -5%，或宽度 < 30% | 3天 |
| 🟡 震荡 | 其他 | 即时 |

### 因子体系

| 因子 | 说明 | 牛市权重 | 熊市权重 |
|:---|:---|:---:|:---:|
| mom_10d | 10日动量 | +25% | — |
| mom_20d | 20日动量 | +25% | — |
| vol20 | 20日波动率 | — | -25% |
| dv | 下行波动率 | — | -22% |
| tc | 趋势一致性 | +5% | +12% |
| bo | 突破强度 | +15% | — |
| rsi | RSI | — | -8% |

完整因子列表见 `config/regime_config.json`

---

## ⚙️ 自定义配置

### 修改股票池

编辑 `config/stock_pool.json`：

```json
[
  ["600276", "SH"],
  ["300760", "SZ"]
]
```

### 调整策略参数

编辑 `config/regime_config.json`：

```json
{
  "thresholds": {
    "bull_breadth": 0.55,
    "bear_breadth": 0.35,
    "confirm_days": 3
  },
  "modes": {
    "BULL": {
      "top_n": 4,
      "invest_pct": 1.0,
      "rebal_freq": 10,
      "weights": { ... }
    }
  }
}
```

---

## 📁 项目结构

```
med-factor-strategy/
├── signal.py              # 实时信号生成
├── backtest.py            # 回测脚本
├── requirements.txt       # 依赖（仅 requests）
├── SKILL.md               # Hermes Agent 技能定义
├── config/
│   ├── stock_pool.json    # 标的池（93只医药股）
│   └── regime_config.json # 状态阈值 + 因子权重
├── src/
│   ├── factors.py         # 因子计算库（15个因子）
│   ├── regime.py          # 市场状态检测
│   ├── strategy.py        # 核心策略引擎
│   └── data.py            # 数据获取模块
├── docs/
│   └── backtest_report.md # 详细回测报告
├── examples/
│   └── quick_start.py     # 快速上手示例
└── tests/
    └── test_factors.py    # 单元测试
```

---

## ⚠️ 风险提示

1. **过拟合风险** — 回测≠实盘，历史收益不代表未来
2. **交易成本** — 未计入印花税、佣金、滑点
3. **数据源** — 使用新浪财经公开API，非官方数据源
4. **因子衰减** — 动量因子在快速轮动行情中可能失效
5. **流动性** — 部分小市值标的可能无法按收盘价成交

---

## 📄 License

[MIT](LICENSE)

---

## 🤝 Contributing

欢迎提交 Issue 和 PR！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/amazing-factor`)
3. 提交更改 (`git commit -m 'Add amazing factor'`)
4. 推送分支 (`git push origin feature/amazing-factor`)
5. 创建 Pull Request

---

> **免责声明：** 本项目仅供学习和研究，不构成任何投资建议。市场有风险，投资需谨慎。
