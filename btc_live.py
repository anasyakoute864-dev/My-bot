"""BTC سكالب بالفوليم (نفس BTCVolumeEA): شموع 5د من OKX BTC-USDT (فيها فوليم حقيقي). تجريبي، الباكتيست ما فيهش ربح مؤكد."""
import os, numpy as np, pandas as pd, requests

MODE = os.getenv("BTC_MODE", "A")
RVOL = float(os.getenv("BTC_RVOL", "1.5")); SL_ATR = float(os.getenv("BTC_SL", "1.0")); TP_ATR = float(os.getenv("BTC_TP", "1.5"))
BREAK_N = 10; BODY_MIN = 0.5; BAND_SD = 2.0
MIN_ATR_PCT = 0.03; BAR_MIN = 5


def load(n=300):
    r = requests.get("https://www.okx.com/api/v5/market/candles", params={"instId": "BTC-USDT", "bar": "5m", "limit": n}, timeout=20).json()
    rows = r.get("data") or []
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume", "vc", "vq", "cf"])
    df = df[df.cf == "1"][["ts", "open", "high", "low", "close", "volume"]].astype(float)   # شموع مسدودة فقط
    df.index = pd.to_datetime(df.ts, unit="ms", utc=True)
    return df.drop(columns="ts").sort_index()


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
            if r.close > r.open and r.close > r.hh and r.close > r.vwap: return 1
            if r.close < r.open and r.close < r.ll and r.close < r.vwap: return -1
    elif MODE == "B":
        p = d.iloc[i - 1]
        if r.close > r.vwap and r.close > r.ema and p.low <= p.vwap + 0.2 * p.atr and r.close > r.open: return 1
        if r.close < r.vwap and r.close < r.ema and p.high >= p.vwap - 0.2 * p.atr and r.close < r.open: return -1
    else:
        if r.sd > 0 and r.low < r.vwap - BAND_SD * r.sd and r.pos > 0.6: return 1
        if r.sd > 0 and r.high > r.vwap + BAND_SD * r.sd and r.pos < 0.4: return -1
    return 0


def detect(df, now, stale_min=12):
    """إشارة على آخر شمعة مسدودة إلا كانت جديدة (<= stale_min دقيقة من إغلاقها)"""
    d = prep(df)
    if len(d) < 60: return None
    t = d.index[-1]
    if (now - t).total_seconds() / 60 - BAR_MIN > stale_min: return None
    s = side_of(d, len(d) - 1)
    if not s: return None
    r = d.iloc[-1]; e = float(r.close); a = float(r.atr)
    return {"key": f"btc{MODE}{int(t.timestamp())}", "t": t, "side": s, "entry": e, "sl": e - s * SL_ATR * a, "tp": e + s * TP_ATR * a, "rvol": float(r.rvol), "atr": a}


def evaluate(df, pos):
    """واش الصفقة المفتوحة ضربات الهدف ولا الستوب من بعد الدخول (الستوب أولاً فنفس الشمعة)"""
    d = df[df.index > pd.Timestamp(pos["t"])]
    for t, r in d.iterrows():
        if (pos["side"] == 1 and r.low <= pos["sl"]) or (pos["side"] == -1 and r.high >= pos["sl"]):
            return "sl", (pos["sl"] - pos["entry"]) * pos["side"]
        if (pos["side"] == 1 and r.high >= pos["tp"]) or (pos["side"] == -1 and r.low <= pos["tp"]):
            return "tp", (pos["tp"] - pos["entry"]) * pos["side"]
    return None, 0.0
