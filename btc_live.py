"""BTC سكالب بالفوليم (نفس BTCVolumeEA): شموع 5د من OKX BTC-USDT (فيها فوليم حقيقي). تجريبي، الباكتيست ما فيهش ربح مؤكد."""
import os, numpy as np, pandas as pd, requests

MODE = os.getenv("BTC_MODE", "A")
RVOL = float(os.getenv("BTC_RVOL", "1.5")); SL_ATR = float(os.getenv("BTC_SL", "1.0")); TP_ATR = float(os.getenv("BTC_TP", "1.5"))
BREAK_N = 10; BODY_MIN = 0.5; BAND_SD = 2.0
MIN_ATR_PCT = 0.03; BAR_MIN = 5
BR_MIN = float(os.getenv("BTC_DELTA", "0.52"))   # فوليم الشراء/البيع: شراء خاصو ≥ هاد النسبة من الفوليم، بيع ≤ 1-هاد النسبة (0 = مطفي)


def load(n=300):
    r = requests.get("https://www.okx.com/api/v5/market/candles", params={"instId": "BTC-USDT", "bar": "5m", "limit": n}, timeout=20).json()
    rows = r.get("data") or []
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume", "vc", "vq", "cf"])
    df = df[df.cf == "1"][["ts", "open", "high", "low", "close", "volume"]].astype(float)   # شموع مسدودة فقط
    df.index = pd.to_datetime(df.ts, unit="ms", utc=True)
    df = df.drop(columns="ts").sort_index()
    df["br"] = np.nan
    try:   # فوليم الشراء/البيع الحقيقي (taker buy/sell) من OKX، كيبان غير آخر ~48 ساعة
        t = requests.get("https://www.okx.com/api/v5/rubik/stat/taker-volume", params={"ccy": "BTC", "instType": "SPOT", "period": "5m", "limit": 500}, timeout=20).json().get("data") or []
        tv = pd.DataFrame(t, columns=["ts", "sell", "buy"]).astype(float)
        tv.index = pd.to_datetime(tv.ts, unit="ms", utc=True)
        df["br"] = (tv.buy / (tv.buy + tv.sell)).reindex(df.index)
    except Exception as e:
        print("taker volume failed:", type(e).__name__, e)
    return df


def prep(d):
    d = d.copy(); tp = (d.high + d.low + d.close) / 3; day = d.index.date
    pv = (tp * d.volume).groupby(day).cumsum(); vv = d.volume.groupby(day).cumsum().replace(0, np.nan)
    d["vwap"] = pv / vv
    d["sd"] = np.sqrt(((tp - d.vwap) ** 2 * d.volume).groupby(day).cumsum() / vv)
    d["rvol"] = d.volume / d.volume.rolling(20).mean().shift(1)
    pc = d.close.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    d["ema"] = d.close.ewm(span=50, adjust=False).mean()
    d["hh"] = d.high.rolling(BREAK_N).max().shift(1); d["ll"] = d.low.rolling(BREAK_N).min().shift(1)
    rng = (d.high - d.low).replace(0, np.nan)
    d["body"] = (d.close - d.open).abs() / rng; d["pos"] = (d.close - d.low) / rng
    return d


def side_of(d, i):
    r = d.iloc[i]
    if any(np.isnan(x) for x in (r.atr, r.rvol, r.vwap)) or r.rvol < RVOL or r.atr / r.close * 100 < MIN_ATR_PCT:
        return 0
    if MODE == "A":
        if r.body >= BODY_MIN:
            br_ok = lambda sd: BR_MIN <= 0 or np.isnan(r.br) or (r.br >= BR_MIN if sd == 1 else r.br <= 1 - BR_MIN)
            if r.close > r.open and r.close > r.hh and r.close > r.vwap and br_ok(1): return 1
            if r.close < r.open and r.close < r.ll and r.close < r.vwap and br_ok(-1): return -1
    elif MODE == "B":
        p = d.iloc[i - 1]
        if r.close > r.vwap and r.close > r.ema and p.low <= p.vwap + 0.2 * p.atr and r.close > r.open: return 1
        if r.close < r.vwap and r.close < r.ema and p.high >= p.vwap - 0.2 * p.atr and r.close < r.open: return -1
    else:
        if r.sd > 0 and r.low < r.vwap - BAND_SD * r.sd and r.pos > 0.6: return 1
        if r.sd > 0 and r.high > r.vwap + BAND_SD * r.sd and r.pos < 0.4: return -1
    return 0


def _sig(d, i):
    s_ = side_of(d, i)
    if not s_: return None
    r = d.iloc[i]; e = float(r.close); a = float(r.atr); t = d.index[i]
    return {"key": f"btc{MODE}{int(t.timestamp())}", "t": t, "side": s_, "entry": e, "sl": e - s_ * SL_ATR * a, "tp": e + s_ * TP_ATR * a,
            "rvol": float(r.rvol), "atr": a, "br": None if np.isnan(r.br) else float(r.br)}


def detect_all(df, now, window_min=50):
    """كل الإشارات فآخر window_min دقيقة (مرتبة من الأقدم)، ماشي غير آخر شمعة"""
    d = prep(df)
    out = []
    if len(d) < 60: return out
    for i in range(len(d)):
        if (now - d.index[i]).total_seconds() / 60 - BAR_MIN > window_min: continue
        x = _sig(d, i)
        if x: out.append(x)
    return out


def evaluate(df, pos):
    """واش الصفقة المفتوحة ضربات الهدف ولا الستوب من بعد الدخول (الستوب أولاً فنفس الشمعة)"""
    d = df[df.index > pd.Timestamp(pos["t"])]
    for t, r in d.iterrows():
        if (pos["side"] == 1 and r.low <= pos["sl"]) or (pos["side"] == -1 and r.high >= pos["sl"]):
            return "sl", (pos["sl"] - pos["entry"]) * pos["side"], t
        if (pos["side"] == 1 and r.high >= pos["tp"]) or (pos["side"] == -1 and r.low <= pos["tp"]):
            return "tp", (pos["tp"] - pos["entry"]) * pos["side"], t
    return None, 0.0, None


def detect(df, now, stale_min=12):
    xs = detect_all(df, now, stale_min)
    return xs[-1] if xs else None
