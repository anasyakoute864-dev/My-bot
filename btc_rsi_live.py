"""BTC بعد التشبع: RSI(14) <= 20 (شراء) ولا >= 80 (بيع) فالشمعة اللي قبل + شمعة تأكيد. ستوب 2.5 ATR وهدف 1 ATR. فريمات 5د و15د (OKX BTC-USDT)."""
import os, numpy as np, pandas as pd, requests
LO = float(os.getenv("BTC_RSI_LO", "20")); SL_ATR = float(os.getenv("BTC_RSI_SL", "2.5")); TP_ATR = float(os.getenv("BTC_RSI_TP", "1.0"))
MIN = {"5m": 5, "15m": 15}


def load(tf, n=300):
    r = requests.get("https://www.okx.com/api/v5/market/candles", params={"instId": "BTC-USDT", "bar": tf, "limit": n}, timeout=20).json()
    df = pd.DataFrame(r.get("data") or [], columns=["ts", "open", "high", "low", "close", "volume", "vc", "vq", "cf"])
    df = df[df.cf == "1"][["ts", "open", "high", "low", "close"]].astype(float)
    df.index = pd.to_datetime(df.ts, unit="ms", utc=True)
    return df.drop(columns="ts").sort_index()


def prep(df):
    d = df.copy(); c = d.close; pc = c.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    dl = c.diff(); up = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); dn = (-dl.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    d["rsi"] = 100 - 100 / (1 + up / dn)
    d["ema"] = c.ewm(span=200, adjust=False).mean(); d["dist"] = (c - d.ema) / d.atr      # مسافة السعر على EMA200 بالـATR
    return d


def signals(df, tf, now, window_min=50, trend_k=None):
    d = prep(df); out = []
    for i in range(30, len(d)):
        t = d.index[i]
        if (now - t).total_seconds() / 60 - MIN[tf] > window_min: continue
        r, p = d.iloc[i], d.iloc[i - 1]
        if np.isnan(p.rsi) or np.isnan(r.atr): continue
        s = 0
        if p.rsi <= LO and r.close > r.open and r.close > p.close: s = 1
        if p.rsi >= 100 - LO and r.close < r.open and r.close < p.close: s = -1
        if not s: continue
        if trend_k is not None and not np.isnan(r.dist) and ((s == 1 and r.dist <= -trend_k) or (s == -1 and r.dist >= trend_k)): continue   # ضد اتجاه قوي: ما ندخلوش
        e = float(r.close); a = float(r.atr)
        out.append({"key": f"btcr{'k' if trend_k is not None else ''}{tf}{int(t.timestamp())}", "tf": tf, "t": str(t), "side": s, "entry": e, "sl": e - s * SL_ATR * a, "tp": e + s * TP_ATR * a,
                    "risk": SL_ATR * a, "rsi": float(p.rsi)})
    return out
