# OKX 全品种技术分析评分工具

> 对任意 OKX 合约品种输出多空评分报告。无需 API Key，零成本。

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/Python-3.11+-green.svg)](https://www.python.org/)

---

## 🤖 AI Agent 一键安装（推荐）

OpenClaw / QClaw 用户直接说：

> **「装 https://github.com/Baiwhiter/okx-cex-ta-v2」**

AI Agent 会自动完成：克隆仓库 → 安装 OKX CLI → 安装 Python 依赖 → 验证安装成功。

安装完成后说「分析 BTC」即可开始分析。

---

## 👤 手动安装（人类用户）

### 第一步：克隆仓库

```bash
git clone https://github.com/Baiwhiter/okx-cex-ta-v2.git
cd okx-cex-ta-v2
```

### 第二步：安装依赖

```bash
npm install -g @okx_ai/okx-trade-cli
pip install pandas numpy scipy
```

### 第三步：运行分析

```bash
# BTC 永续合约
python scripts/okx_ta.py --inst BTC-USDT-SWAP

# ETH 现货
python scripts/okx_ta.py --inst ETH-USDT --main 4H --hc 1D

# SOL 永续短线
python scripts/okx_ta.py --inst SOL-USDT-SWAP --main 15m --hc 1H
```

看到评分报告输出 → ✅ 成功！

---

## 支持品种

| 类型 | instId 示例 |
|------|-----------|
| 永续合约 | `BTC-USDT-SWAP`、`ETH-USDT-SWAP` |
| 现货 | `BTC-USDT`、`ETH-USDT`、`SOL-USDT` |
| 期货 | `BTC-USDT-250328`（YYYYMMDD 到期日）|
| 期权 | `BTC-USD-250328-95000-C` |

## 命令行参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--inst` | **必填** | 品种 instId |
| `--main` | `1H` | 主分析周期 |
| `--hc` | `4H` | 高周期通道周期 |
| `--limit` | `300` | K 线数量 |

---

## 报告解读

```
================================================================
  ETH-USDT-SWAP  技术分析评分报告
  周期: 1H (主) + 4H (通道)
================================================================
  当前价格: $1,871.06  |  ATR(14): $8.50
  多空评分: [LONG] 7.0分 左侧试探  |  [SHORT] 6.5分 左侧试探
  方向偏向: 中性
----------------------------------------------------------------
  [ 多头触发因子 ]
    + 价格刺破4H通道下轨后收回
    + 锤子线(长下影线)
    + RSI超卖
    + 多头盈亏比达标
================================================================
  综合建议
    LONG:  7.0分 → 左侧试探（小仓试错）
    SHORT: 6.5分 → 左侧试探（小仓试错）
================================================================
```

### 信号等级

| 评分 | 信号 | 怎么做 |
|------|------|--------|
| ≥ 10 | 🟢 强信号 | 可轻仓入场 |
| 8~9.9 | 🟢 右侧确认 | 等回踩后入场 |
| 6~7.9 | 🟡 左侧试探 | 小仓试错，带好止损 |
| < 4 | 🔴 不入场 | 理由不足 |
| ⛔ | 风险否决 | 系统主动禁止 |

---

## 项目结构

```
okx-cex-ta-v2/
├── SKILL.md              # AI Agent 安装说明书（一键安装用）
├── README.md             # 本文件
└── scripts/
    └── okx_ta.py       # 主分析脚本
```

---

## ⚠️ 免责声明

本工具仅供技术分析学习与研究使用，**不构成任何投资建议**。市场有风险，实际交易前请做好风险管理。

## License

MIT License — 自由使用、修改、分发，引用请注明来源。
