"""
OKX 全品种技术分析评分脚本 v2
用法: python okx_ta.py --inst <instId> [--main 1H] [--hc 4H] [--limit 300]
示例: python okx_ta.py --inst ETH-USDT-SWAP
      python okx_ta.py --inst BTC-USDT --main 4H --hc 1D
"""

import json, sys, os, argparse, subprocess
import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding='utf-8')

# ─────────────────────────────────────────────
# CLI 参数解析
# ─────────────────────────────────────────────
parser = argparse.ArgumentParser(description="OKX Technical Analysis Scoring")
parser.add_argument("--inst",  required=True, help="instId, e.g. BTC-USDT-SWAP, ETH-USDT, SOL-USDT")
parser.add_argument("--main",  default="1H",  help="Main analysis period (default: 1H)")
parser.add_argument("--hc",    default="4H",   help="High-cycle channel period (default: 4H)")
parser.add_argument("--limit", type=int, default=300, help="Main period candle count (default: 300)")
args = parser.parse_args()

INST  = args.inst
MAIN  = args.main
HC    = args.hc
LIMIT = args.limit

WORKSPACE = r"C:\Users\Baiwh\.qclaw\workspace-agent-bf9dc8ca"
CLI_PATH  = os.path.expandvars(r"%APPDATA%\QClaw\npm-global\node_modules\@okx_ai\okx-trade-cli\dist\index.js")

# ─────────────────────────────────────────────
# 数据加载
# ─────────────────────────────────────────────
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
    # 丢弃最后一根未收盘的 K 线
    last_ts = df["ts"].iloc[-1]
    return df[df["ts"] < last_ts].reset_index(drop=True)

def smart_round_levels(price):
    if price >= 100000:
        step = 5000
    elif price >= 10000:
        step = 1000
    elif price >= 1000:
        step = 100
    elif price >= 100:
        step = 10
    elif price >= 10:
        step = 1
    elif price >= 1:
        step = 0.1
    else:
        step = 0.001
    base = int(price // step) * step
    return [round(base - step, 6), round(base, 6),
            round(base + step, 6), round(base + 2 * step, 6)]

def ema(s, n):
    out = np.zeros(len(s))
    out[0] = s[0]
    for i in range(1, len(s)):
        out[i] = (s[i] - out[i-1]) * (2/(n+1)) + out[i-1]
    return out

# ─────────────────────────────────────────────
# 提取数据
# ─────────────────────────────────────────────
def ps_json(cmd, label):
    """通过 PowerShell 执行命令，结果写入临时 JSON 文件（utf-8-sig 编码）"""
    out_path = os.path.join(WORKSPACE, f"_data_{label}.json")
    ps_cmd = f'{cmd} | Out-File -FilePath "{out_path}" -Encoding UTF8'
    result = subprocess.run(["powershell", "-Command", ps_cmd],
                           capture_output=True, timeout=30)
    # 验证文件非空
    if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
        raise RuntimeError(f"Failed to fetch data for {label}. stderr: {result.stderr.decode('utf-8', errors='ignore')}")
    return out_path

main_json = ps_json(f'node "{CLI_PATH}" market candles {INST} --bar {MAIN} --limit {LIMIT} --json', "main")
hc_json   = ps_json(f'node "{CLI_PATH}" market candles {INST} --bar {HC}   --limit 100 --json', "hc")

print(f"[DATA] Fetching {INST} {MAIN} ({LIMIT} bars) ...")
print(f"[DATA] Fetching {INST} {HC} (channel bars) ...")

df_main = load_okx_json(main_json)
df_hc   = load_okx_json(hc_json)

print(f"[DATA] Main: {len(df_main)} bars | HC: {len(df_hc)} bars")

close = df_main["close"].values
highs = df_main["high"].values
lows  = df_main["low"].values
opens = df_main["open"].values
vols  = df_main["vol"].values
n     = len(close)

last_close = close[-1]
last_high  = highs[-1]
last_low   = lows[-1]
last_dt    = pd.to_datetime(df_main["ts"].iloc[-1], unit="ms")
price_str  = f"${last_close:,.4f}" if last_close < 10 else f"${last_close:,.2f}"

# ─────────────────────────────────────────────
# 指标计算
# ─────────────────────────────────────────────
# ATR
tr = np.maximum(highs[1:] - lows[1:],
                np.maximum(np.abs(highs[1:] - close[:-1]),
                           np.abs(lows[1:] - close[:-1])))
atr = np.full(n, np.nan)
atr[14:] = pd.Series(tr[13:]).rolling(14).mean()
atr14 = float(atr[~np.isnan(atr)][-1])

# 高周期线性回归通道
hclose = df_hc["close"].values
LB = min(100, len(hclose))
h_y = hclose[-LB:]
h_x = np.arange(LB)
coef = np.polyfit(h_x, h_y, 1)
slope, intercept = coef
hc_mid   = float(intercept + slope * (LB - 1))
hc_std   = float(np.std(h_y - (intercept + slope * h_x)))
hc_upper = hc_mid + 2 * hc_std
hc_lower = hc_mid - 2 * hc_std
atr_zone = 0.35 * atr14

# RSI
delta = pd.Series(close).diff()
gain  = delta.clip(lower=0).rolling(14).mean()
loss  = (-delta.clip(upper=0)).rolling(14).mean()
rsi   = (100 - 100 / (1 + gain / loss.replace(0, np.nan))).fillna(50).values
rsi_cur = float(rsi[-1])

# MACD
ema12  = ema(close, 12)
ema26  = ema(close, 26)
macd_l = ema12 - ema26
signal = ema(macd_l, 9)
macd_h = macd_l - signal
macd_cur  = float(macd_h[-1])

# 摆动高/低
prev_high = float(np.max(highs[-51:-1]))
prev_low  = float(np.min(lows[-51:-1]))

# 整数位
int_levels = smart_round_levels(last_close)

# K线形态
def candle_type(o, h, l, c):
    body = abs(c - o)
    u_shadow = h - max(o, c)
    l_shadow = min(o, c) - l
    rng = h - l
    if rng == 0 or body / rng < 0.1:
        return "doji"
    if l_shadow >= body * 1.8 and l_shadow / rng >= 0.45:
        return "hammer"
    if u_shadow >= body * 1.8 and u_shadow / rng >= 0.45:
        return "shooting_star"
    return "normal"

candles = [candle_type(opens[i], highs[i], lows[i], close[i]) for i in range(n)]
last_c   = candles[-1]
recent5  = candles[-5:]

# 连续K线
def consec(idx, nb=2):
    if idx < nb:
        return False
    dirs = [1 if close[j] > opens[j] else -1 for j in range(idx-nb+1, idx+1)]
    return len(set(dirs)) == 1

# 量能
vol_ma20  = pd.Series(vols).rolling(20).mean().values
vol_ratio = vols[-1] / vol_ma20[-1] if vol_ma20[-1] != 0 else 0

def absorption(idx, lb=5):
    if idx < lb:
        return False, False
    h_above = all(highs[idx] < highs[j] for j in range(idx-lb, idx))
    l_below = all(lows[idx]  > lows[j]  for j in range(idx-lb, idx))
    return h_above, l_below

abs_h, abs_l = absorption(n-1, 5)

# 背离
def detect_div(prices, ind, win=10):
    if len(prices) < win * 2 + 1:
        return False, False
    cp, pp = prices[-win:], prices[-win*2:-win]
    ci, pi = ind[-win:], ind[-win*2:-win]
    bear = (cp.max() > pp.max()) and (ci.max() <= pi.max())
    bull = (cp.min() < pp.min()) and (ci.min() >= pi.min())
    return bear, bull

rsi_bear, rsi_bull = detect_div(close, rsi, 10)
macd_bear, macd_bull = detect_div(close, macd_h, 10)

# 动能减弱
def momentum_weak(hist, nb=2):
    if len(hist) < nb + 1:
        return False, False
    rec = list(hist[-(nb+1):])
    bear_w = all(rec[i] < 0 for i in range(nb+1)) and all(rec[i+1] > rec[i] for i in range(nb))
    bull_w = all(rec[i] > 0 for i in range(nb+1)) and all(rec[i+1] < rec[i] for i in range(nb))
    return bear_w, bull_w

weak_bear, weak_bull = momentum_weak(macd_h, 2)

# 价格结构
def price_struct(prices, win=20):
    if len(prices) < win + 1:
        return "unknown"
    cur, prv = prices[-win:], prices[-win-1:-1]
    if cur.max() > prv.max() and cur.min() > prv.min():
        return "higher_highs_higher_lows"
    elif cur.max() < prv.max() and cur.min() < prv.min():
        return "lower_highs_lower_lows"
    elif cur.max() > prv.max() and cur.min() < prv.min():
        return "range_expansion"
    return "range_bound"

structure = price_struct(close, 20)

# ─────────────────────────────────────────────
# 评分系统
# ─────────────────────────────────────────────
W = {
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

long_score  = 0.0
short_score = 0.0
long_triggers  = []
short_triggers = []

# 通道距离
dist_upper = abs(last_close - hc_upper)
dist_lower = abs(last_close - hc_lower)
dist_mid   = abs(last_close - hc_mid)

# 刺破收回
if last_close < hc_upper and last_low < hc_upper and last_close > hc_mid:
    short_score += W["pierce_reclaim"]
    short_triggers.append(f"价格刺破{HC}通道上轨后回落")

if last_close > hc_lower and last_high > hc_lower and last_close < hc_mid:
    long_score += W["pierce_reclaim"]
    long_triggers.append(f"价格刺破{HC}通道下轨后收回")

# 贴近通道
if dist_upper < atr_zone:
    short_score += W["near_channel"]
    short_triggers.append(f"贴近{HC}通道上轨({price_str} vs ${hc_upper:,.2f})")
if dist_lower < atr_zone:
    long_score += W["near_channel"]
    long_triggers.append(f"贴近{HC}通道下轨({price_str} vs ${hc_lower:,.2f})")
if dist_mid < atr_zone:
    long_score  += W["near_channel"] * 0.5
    short_score += W["near_channel"] * 0.5
    long_triggers.append(f"位于{HC}通道中轨附近")
    short_triggers.append(f"位于{HC}通道中轨附近")

# 整数位
for lvl in int_levels:
    if abs(last_close - lvl) < atr_zone:
        long_score  += W["near_support"]
        short_score += W["near_support"]
        lbl = f"${lvl:,.4f}" if lvl < 10 else f"${lvl:,.2f}"
        long_triggers.append(f"贴近整数位 {lbl}")
        short_triggers.append(f"贴近整数位 {lbl}")

# 摆动高/低
if abs(last_close - prev_high) < atr_zone:
    short_score += W["near_support"]
    short_triggers.append(f"接近前高 ${prev_high:,.2f}")
if abs(last_close - prev_low) < atr_zone:
    long_score += W["near_support"]
    long_triggers.append(f"接近前低 ${prev_low:,.2f}")

# K线形态
if last_c == "hammer":
    long_score += W["long_shadow"]
    long_triggers.append("锤子线(长下影线)")
elif last_c == "shooting_star":
    short_score += W["long_shadow"]
    short_triggers.append("射击星(长上影线)")

if consec(n-1, 2):
    d = "多" if close[-1] > opens[-1] else "空"
    if d == "多":
        long_score += W["consecutive_k"]
        long_triggers.append("连续2根阳线")
    else:
        short_score += W["consecutive_k"]
        short_triggers.append("连续2根阴线")

# 量能
if vol_ratio >= 1.5 and abs_h:
    short_score += W["volSurge_nb"]
    short_triggers.append(f"放量({vol_ratio:.1f}x)但不破前高")
if vol_ratio >= 1.5 and abs_l:
    long_score += W["volSurge_nb"]
    long_triggers.append(f"放量({vol_ratio:.1f}x)但不破前低")

# RSI
if rsi_cur > 70:
    short_score += 1
    short_triggers.append(f"RSI超买({rsi_cur:.1f})")
elif rsi_cur < 30:
    long_score += 1
    long_triggers.append(f"RSI超卖({rsi_cur:.1f})")
elif rsi_cur > 60:
    short_score += 0.5
    short_triggers.append(f"RSI偏强({rsi_cur:.1f})")
elif rsi_cur < 40:
    long_score += 0.5
    long_triggers.append(f"RSI偏弱({rsi_cur:.1f})")

if rsi_bear:
    short_score += W["rsi_div"]
    short_triggers.append("RSI空头背离")
if rsi_bull:
    long_score += W["rsi_div"]
    long_triggers.append("RSI多头背离")

# MACD
if macd_bear:
    short_score += W["macd_div"]
    short_triggers.append("MACD空头背离")
if macd_bull:
    long_score += W["macd_div"]
    long_triggers.append("MACD多头背离")

if weak_bear:
    long_score += W["momentum_weak"]
    long_triggers.append("空头动能减弱(MACD向零轴收缩)")
if weak_bull:
    short_score += W["momentum_weak"]
    short_triggers.append("多头动能减弱(MACD向零轴收缩)")

# 结构
if structure == "higher_highs_higher_lows":
    long_score += W["structure"]
    long_triggers.append("价格结构:更高高点/更高低点")
elif structure == "lower_highs_lower_lows":
    short_score += W["structure"]
    short_triggers.append("价格结构:更低高点/更低低点")

# 止损/盈亏比
sl_long  = min(float(np.min(lows[-20:])) - atr14 * 0.15, hc_upper + atr14 * 0.15)
sl_short = max(float(np.max(highs[-20:])) + atr14 * 0.15, hc_lower - atr14 * 0.15)

tp1l, tp2l, tp3l = hc_mid, hc_upper, prev_high
tp1s, tp2s, tp3s = hc_mid, hc_lower, prev_low

rr_l1 = (tp1l - last_close) / (last_close - sl_long) if last_close > sl_long else 0
rr_l2 = (tp2l - last_close) / (last_close - sl_long) if last_close > sl_long else 0
rr_s1 = (last_close - tp1s) / (sl_short - last_close) if sl_short > last_close else 0
rr_s2 = (last_close - tp2s) / (sl_short - last_close) if sl_short > last_close else 0

if rr_l1 >= 1.8 or rr_l2 >= 1.8:
    long_score += W["rr_ratio"]
    long_triggers.append(f"多头盈亏比达标({rr_l1:.2f}/{rr_l2:.2f})")
if rr_s1 >= 1.8 or rr_s2 >= 1.8:
    short_score += W["rr_ratio"]
    short_triggers.append(f"空头盈亏比达标({rr_s1:.2f}/{rr_s2:.2f})")

long_score  = min(long_score,  10)
short_score = min(short_score, 10)

# ─────────────────────────────────────────────
# 风险否决
# ─────────────────────────────────────────────
veto_reasons = []

if structure == "lower_highs_lower_lows" and rsi_cur < 40 and last_c != "hammer":
    long_score = min(long_score, 3.5)
    veto_reasons.append("[LONG VETO] 空头结构无反转形态")

if structure == "higher_highs_higher_lows" and rsi_cur > 60 and last_c != "shooting_star":
    short_score = min(short_score, 3.5)
    veto_reasons.append("[SHORT VETO] 多头结构无反转形态")

sl_dist_l = last_close - sl_long
sl_dist_s = sl_short - last_close

if sl_dist_l > 3 * atr14:
    long_score = min(long_score, 3.5)
    veto_reasons.append(f"[LONG VETO] 止损距({sl_dist_l:.0f}) > 3xATR({3*atr14:.0f})")

if sl_dist_s > 3 * atr14:
    short_score = min(short_score, 3.5)
    veto_reasons.append(f"[SHORT VETO] 止损距({sl_dist_s:.0f}) > 3xATR({3*atr14:.0f})")

# ─────────────────────────────────────────────
# 评分映射
# ─────────────────────────────────────────────
def sig_label(score, direction):
    v = any(f"[{direction} VETO]" in r for r in veto_reasons)
    if v or score < 4:
        return f"[{direction}] {score:.1f}分 不入场", "NO_ENTRY"
    elif score >= 10:
        return f"[{direction}] {score:.1f}分 强信号", "STRONG"
    elif score >= 8:
        return f"[{direction}] {score:.1f}分 右侧确认", "CONFIRMED"
    elif score >= 6:
        return f"[{direction}] {score:.1f}分 左侧试探", "WEAK"
    else:
        return f"[{direction}] {score:.1f}分 观察", "WATCH"

long_lbl,  long_act  = sig_label(long_score,  "LONG")
short_lbl, short_act = sig_label(short_score, "SHORT")

if abs(long_score - short_score) < 1:
    bias = "中性"
elif long_score > short_score:
    bias = f"多头偏向 ({long_score:.1f} vs {short_score:.1f})"
else:
    bias = f"空头偏向 ({short_score:.1f} vs {long_score:.1f})"

# ─────────────────────────────────────────────
# 打印报告
# ─────────────────────────────────────────────
atr_str = f"${atr14:,.4f}" if atr14 < 1 else f"${atr14:,.2f}"

print(f"""
================================================================
  {INST}  技术分析评分报告
  周期: {MAIN} (主) + {HC} (通道) | 更新时间: {last_dt}
================================================================
  当前价格: {price_str}  |  ATR(14): {atr_str}
  多空评分: {long_lbl}  |  {short_lbl}
  方向偏向: {bias}
----------------------------------------------------------------
  [ 多头触发因子 ({len(long_triggers)}项) ]
""")
for t in long_triggers:
    print(f"    + {t}")
if not long_triggers:
    print("    (无)")

print(f"""
  [ 空头触发因子 ({len(short_triggers)}项) ]
""")
for t in short_triggers:
    print(f"    + {t}")
if not short_triggers:
    print("    (无)")

print(f"""
  [ 风险否决 ({len(veto_reasons)}项) ]
""")
for r in veto_reasons:
    print(f"    ! {r}")
if not veto_reasons:
    print("    (无否决)")

sl_l_str = f"${sl_long:,.4f}" if sl_long < 10 else f"${sl_long:,.2f}"
sl_s_str = f"${sl_short:,.4f}" if sl_short < 10 else f"${sl_short:,.2f}"

print(f"""
----------------------------------------------------------------
  [{HC} 线性回归通道]
    上轨: {price_str.replace('$','$') if last_close>1000 else '$'+f'{hc_upper:,.4f}'} → 上轨 ${hc_upper:,.2f}  中轨 ${hc_mid:,.2f}  下轨 ${hc_lower:,.2f}
  [ 关键价位]
    前高: ${prev_high:,.2f}  |  前低: ${prev_low:,.2f}
    整数位: {[f'${x:,.4f}' if x<10 else f'${x:,.2f}' for x in int_levels]}
----------------------------------------------------------------
  [ 多头止损/止盈]
    止损: {sl_l_str}  (距 {sl_dist_l:.0f} = {sl_dist_l/atr14:.1f}xATR)
    TP1:  ${tp1l:,.2f}  TP2:  ${tp2l:,.2f}  TP3:  ${tp3l:,.2f}
    盈亏比: {rr_l1:.2f} / {rr_l2:.2f}  (达标线 1.8)
----------------------------------------------------------------
  [ 空头止损/止盈]
    止损: {sl_s_str}  (距 {sl_dist_s:.0f} = {sl_dist_s/atr14:.1f}xATR)
    TP1:  ${tp1s:,.2f}  TP2:  ${tp2s:,.2f}  TP3:  ${tp3s:,.2f}
    盈亏比: {rr_s1:.2f} / {rr_s2:.2f}  (达标线 1.8)
----------------------------------------------------------------
  [ 辅助指标]
    RSI(14):  {rsi_cur:.1f}  {'[超买]' if rsi_cur>70 else '[超卖]' if rsi_cur<30 else '[偏强]' if rsi_cur>60 else '[偏弱]' if rsi_cur<40 else ''}
    MACD柱:  {macd_cur:+.4f}  {'[零轴上方-多头区]' if macd_cur>0 else '[零轴下方-空头区]'}
    价格结构: {structure}
    成交量:   {vol_ratio:.2f}x(MA20)  {'[放量]' if vol_ratio>=1.5 else '[缩量]'}
    最近5K线: {recent5}
================================================================
  综合建议
    LONG:  {long_lbl}
    SHORT: {short_lbl}
================================================================
""")
