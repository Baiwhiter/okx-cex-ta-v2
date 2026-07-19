---
name: okx-cex-ta
description: >
  OKX 全品种技术分析评分工作流。分析前让用户选择品种（永续合约/期货/期权/现货），
  自动提取行情数据并输出多空评分报告。
  触发词：「分析XXX」、「技术分析」、「多空评分」、「查指标」、「做TA」。
  无需 API 密钥，全部免费读。
license: MIT
metadata:
  author: agent
  version: "2.0.0"
  requires:
    bins: ["node", "python"]
    packages: ["@okx_ai/okx-trade-cli"]
  install:
    - id: npm
      kind: node
      package: "@okx_ai/okx-trade-cli"
      label: "OKX Trade CLI"
---

# OKX 全品种技术分析评分工作流 v2

> 选品种 → 拉行情 → 跑指标 → 输出多空评分报告

---

## 工作流总览

```
用户选择品种
     │
     ▼
┌─────────────┐    ┌──────────────┐
│ 发现可交易  │    │ OKX CLI      │
│ 品种列表    │───►│ 提取 K 线    │
└─────────────┘    └──────────────┘
                          │
                          ▼ JSON 文件
                     ┌──────────────┐
                     │ Python 分析  │
                     │ (指标+评分)  │
                     └──────────────┘
                          │
                          ▼
                   多空评分技术报告
```

---

## 第一步：安装依赖

### 1.1 安装 OKX CLI

```powershell
npm install -g @okx_ai/okx-trade-cli
```

若 `okx` 命令不可用，用绝对路径调用：
```powershell
node C:\Users\<用户名>\AppData\Roaming\QClaw\npm-global\node_modules\@okx_ai\okx-trade-cli\dist\index.js market ticker BTC-USDT
```

### 1.2 确认 Python 依赖

```powershell
python -c "import pandas; import numpy; import scipy; print('ok')"
```
缺失时安装：`pip install pandas numpy scipy`

---

## 第二步：品种选择（分析前必须）

### 2.1 快速指定品种

用户直接指定 instId，直接跳过选择步骤。

| 品种类型 | instId 示例 |
|---------|------------|
| 现货 | `BTC-USDT`、`ETH-USDT`、`SOL-USDT` |
| 永续合约 | `BTC-USDT-SWAP`、`ETH-USDT-SWAP`、`SOL-USDT-SWAP` |
| 期货 | `BTC-USDT-250328`（到期日格式）|
| 期权 | `BTC-USD-250328-95000-C`（行权价+方向）|

### 2.2 用户未指定时——列出可用品种

使用 OKX CLI 筛选合约，按成交量排序展示前 20 名：

```powershell
# 永续合约热门榜（按 24h 成交量排序）
node <cli> market filter --instType SWAP --sortBy volUsd24h --sortOrder desc --limit 20 --json

# 期货合约热门榜
node <cli> market filter --instType FUTURES --sortBy volUsd24h --sortOrder desc --limit 20 --json

# 现货热门榜（默认只查 USDT 交易对）
node <cli> market filter --instType SPOT --quoteCcy USDT --sortBy volUsd24h --sortOrder desc --limit 20 --json
```

### 2.3 让用户选择

将筛选结果整理为列表，格式：

```
【OKX 永续合约 - 热门榜】
  1. BTC-USDT-SWAP   $64,480  (+0.66%)  24h成交量 $12.8亿
  2. ETH-USDT-SWAP   $3,420   (+1.12%)  24h成交量 $5.2亿
  3. SOL-USDT-SWAP   $178.5   (-0.33%)  24h成交量 $2.1亿
  ...

请输入品种编号或直接输入 instId（如 BTC-USDT-SWAP）：
```

---

## 第三步：确认 instId 有效

分析前验证品种是否存在：

```powershell
node <cli> market ticker <用户选择的instId>
```

若返回价格信息则有效，若报错则提示用户重新选择。

---

## 第四步：提取行情数据

### 4.1 主周期 + 高周期双轨提取

```powershell
# 主周期 K 线（默认 1H，用户可改为 4H/1D）
node <cli> market candles <instId> --bar 1H --limit 300 --json | Out-File data_main.json -Encoding UTF8

# 高周期通道数据（默认 4H，用于线性回归通道）
node <cli> market candles <instId> --bar 4H --limit 100 --json | Out-File data_hc.json -Encoding UTF8
```

### 4.2 周期推荐规则

| 交易类型 | 推荐主周期 | 高周期通道 |
|---------|---------|---------|
| 现货 / 永续 | `1H` | `4H` |
| 短线日内 | `15m` | `1H` |
| 中线波段 | `4H` | `1D` |

### 4.3 instId 类型速查

```
现货：      BTC-USDT   ETH-USDT   SOL-USDT
永续合约：  BTC-USDT-SWAP   ETH-USDT-SWAP
期货：      BTC-USDT-250328  （格式：币种-计价货币-YYYYMMDD）
期权：      BTC-USD-250328-95000-C  （C=Call P=Put）
指数：      BTC-USD  （不是 USDT）
```

---

## 第五步：运行技术分析

### 5.1 调用分析脚本

```powershell
$env:PYTHONIOENCODING = "utf-8"
python okx_ta.py --inst <instId> --main 1H --hc 4H
```

### 5.2 命令行参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--inst` | （必填）| 品种 instId |
| `--main` | `1H` | 主分析周期 |
| `--hc` | `4H` | 高周期通道周期 |
| `--limit` | `300` | 主周期 K 线根数 |

### 5.3 输出内容

```
instId、当前价格、ATR(14)
多空评分（0-10 分）
方向偏向（多头/空头/中性）
触发因子清单（多头/空头分开）
风险否决原因
4H 线性回归通道（上轨/中轨/下轨）
关键价位（前高/前低/整数位）
止损/TP1/TP2/TP3 价位
盈亏比
辅助指标（RSI、MACD、成交量、K线形态、价格结构）
综合建议
```

---

## Python 脚本模板

### 数据加载

```python
import json, sys, argparse
import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

def load_okx_json(path):
    with open(path, encoding='utf-8-sig') as f:
        raw = json.load(f)
    rows = []
    for item in raw:
        rows.append({
            "ts":    int(item[0]),
            "open":  float(item[1]),
            "high":  float(item[2]),
            "low":   float(item[3]),
            "close": float(item[4]),
            "vol":   float(item[5]),
        })
    df = pd.DataFrame(rows).sort_values("ts").reset_index(drop=True)
    # 丢弃未收盘的最后 K 线
    last_ts = df["ts"].iloc[-1]
    return df[df["ts"] < last_ts].reset_index(drop=True)
```

### 指标计算（通用，不限 BTC）

```python
def compute_atr(highs, lows, closes, period=14):
    tr = np.maximum(highs[1:] - lows[1:],
                    np.maximum(np.abs(highs[1:] - closes[:-1]),
                               np.abs(lows[1:] - closes[:-1])))
    atr = np.full(len(closes), np.nan)
    if len(tr) >= period:
        atr[period:] = pd.Series(tr[period-1:]).rolling(period).mean()
    return atr

def linreg_channel(prices, lookback=100):
    lb = min(lookback, len(prices))
    y = prices[-lb:]
    x = np.arange(lb)
    coef = np.polyfit(x, y, 1)
    slope, intercept = coef[0], coef[1]
    residuals = y - (intercept + slope * x)
    std = float(np.std(residuals))
    mid = float(intercept + slope * (lb - 1))
    return mid, std

def compute_rsi(closes, period=14):
    delta = pd.Series(closes).diff()
    gain  = delta.clip(lower=0).rolling(period).mean()
    loss  = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50).values

def ema(s, n):
    out = np.zeros(len(s))
    out[0] = s[0]
    for i in range(1, len(s)):
        out[i] = (s[i] - out[i-1]) * (2/(n+1)) + out[i-1]
    return out

def compute_macd(closes, fast=12, slow=26, signal=9):
    e12 = ema(closes, fast)
    e26 = ema(closes, slow)
    macd_line = e12 - e26
    sig = ema(macd_line, signal)
    return macd_line, sig, macd_line - sig
```

### 整数位智能适配

```python
def智能整数位(price):
    """根据价格量级自动选择整数间隔"""
    if price >= 100000:
        step = 5000
    elif price >= 10000:
        step = 1000
    elif price >= 1000:
        step = 100
    elif price >= 100:
        step = 10
    else:
        step = 1
    base = int(price // step) * step
    return [base - step, base, base + step, base + 2*step]
```

### 评分框架（可按币种特点调整权重）

```python
# 默认权重（适用于绝大多数币种）
W_DEFAULT = {
    "near_channel":    2,
    "pierce_reclaim":  3,
    "near_support":    1,
    "long_shadow":     2,
    "consecutive_k":   2,
    "rsi_div":         2,
    "macd_div":        2,
    "volSurge_nb":     1,
    "momentum_weak":   1,
    "structure":       1,
    "rr_ratio":        1,
}
```

---

## 完整命令示例

```powershell
# 分析 ETH 永续合约（用户指定）
python okx_ta.py --inst ETH-USDT-SWAP --main 1H --hc 4H

# 分析 SOL 现货（用户指定）
python okx_ta.py --inst SOL-USDT --main 4H --hc 1D

# 自定义周期
python okx_ta.py --inst BTC-USDT-SWAP --main 15m --hc 1H --limit 500
```

---

## 已知问题汇总

| 问题 | 原因 | 解法 |
|------|------|------|
| `okx` 命令找不到 | PATH 不含 npm 全局目录 | 用 `node <绝对路径>` |
| SSL EOF（Python requests）| Windows 证书栈不兼容 | 不走 Python HTTP，直接用 CLI |
| JSON 文件 0 字节 | `2>` 错误重定向覆盖 | 用 `\| Out-File` |
| JSON BOM 报错 | PowerShell Out-File 带 BOM | Python 读取用 `utf-8-sig` |
| 汉字乱码 | Windows 终端 GBK 编码 | `sys.stdout.reconfigure(encoding='utf-8')` |
| 止损方向取反 | 做空止损用了 `min()` | 做多止损取 `min(通道外侧, 结构外侧)`，做空取 `max(...)` |

---

## 可扩展方向

- **币种智能适配：** 高价币（BTC）整数位步长 1000，低价币（DOGE）步长 0.001
- **波动率归一化：** ATR 大的币种适当放宽通道阈值
- **批量扫描模式：** 传入多个 instId，输出多币种评分排行
- **图表输出：** matplotlib/plotly 生成通道图、RSI/MACD 副图
- **多周期共振：** 加入 1D 通道过滤，只在主周期与高周期同向时出击
