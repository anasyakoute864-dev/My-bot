"""الذهب: تراجع فاتجاه صاعد (شراء فقط). 1h على OKX XAUT-USDT.
EMA50 > EMA200 + RSI(14) فالشمعة اللي قبل < 35 + شمعة صاعدة تأكد. ستوب 4 ATR وهدف 1 ATR. (باكتيست GC=F 730 يوم: 101 صفقة، 85% ربح، +567$ لكل 0.01 لوت، رابحة فالنصفين)"""
import os, numpy as np, pandas as pd, requests
SL_ATR = float(os.getenv("GPULL_SL", "4")); TP_ATR = float(os.getenv("GPULL_TP", "1")); RSI_LO = float(os.getenv("GPULL_RSI", "35"))


def load(n=300):
    r = requests.get("https://www.okx.com/api/v5/market/candles", params={"instId": "XAUT-USDT", "bar": "1H", "limit": n}, timeout=20).json()
    df = pd.DataFrame(r.get("data") or [], columns=["ts", "open", "high", "low", "close", "volume", "vc", "vq", "cf"])
    df = df[df.cf == "1"][["ts", "open", "high", "low", "close"]].astype(float)
    df.index = pd.to_datetime(df.ts, unit="ms", utc=True)
    return df.drop(columns="ts").sort_index()


def signals(df, now, window_min=50):
    d = df.copy(); c = d.close; pc = c.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    dl = c.diff(); up = dl.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); dn = (-dl.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    d["rsi"] = 100 - 100 / (1 + up / dn); d["e50"] = c.ewm(span=50, adjust=False).mean(); d["e200"] = c.ewm(span=200, adjust=False).mean()
    out = []
    for i in range(210, len(d)):
        t = d.index[i]
        if (pd.Timestamp(now) - t).total_seconds() / 60 - 60 > window_min: continue
        r, p = d.iloc[i], d.iloc[i - 1]
        if np.isnan(p.rsi) or np.isnan(r.atr): continue
        if r.e50 > r.e200 and p.rsi < RSI_LO and r.close > r.open:
            e = float(r.close); a = float(r.atr)
            out.append({"key": f"gpull{int(t.timestamp())}", "t": str(t), "side": 1, "entry": e, "sl": e - SL_ATR * a, "tp": e + TP_ATR * a, "risk": SL_ATR * a, "rsi": float(p.rsi)})
    return out
