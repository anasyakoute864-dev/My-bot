"""BTC: نبحثو على نسبة ربح عالية (>=80%). كل دخول بسيط (كسر/ارتداد) مع هدف صغير وستوب كبير (ATR). نشوفو واش الربح الصافي كيبقى موجب بعد التكلفة وفالنصفين."""
import yfinance as yf, pandas as pd, numpy as np, itertools
def load(iv, per):
    d = yf.download("BTC-USD", interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]; return d.reset_index(drop=True)
def feats(d):
    c, h, l = d.close.values, d.high.values, d.low.values; pc = np.r_[c[0], c[:-1]]
    atr = pd.Series(np.maximum.reduce([h - l, abs(h - pc), abs(l - pc)])).rolling(14).mean().values
    ema = d.close.ewm(span=50, adjust=False).mean().values
    delta = d.close.diff(); up = delta.clip(lower=0).rolling(14).mean(); dn = (-delta.clip(upper=0)).rolling(14).mean(); rsi = (100 - 100/(1 + up/dn)).values
    ma = d.close.rolling(20).mean(); sd = d.close.rolling(20).std()
    return atr, ema, rsi, ((d.close - ma) / sd).values
def entries(kind, d, f):
    atr, ema, rsi, z = f; c = d.close.values; o = d.open.values; n = len(d); s = np.zeros(n, int)
    for i in range(60, n):
        if np.isnan(atr[i]) or np.isnan(rsi[i]): continue
        if kind == "pullback":      # اتجاه (EMA50) + RSI منخفض/مرتفع
            if c[i] > ema[i] and rsi[i] < 35: s[i] = 1
            if c[i] < ema[i] and rsi[i] > 65: s[i] = -1
        elif kind == "meanrev":     # ارتداد من بولينجر (z=±2)
            if z[i] < -2: s[i] = 1
            if z[i] > 2: s[i] = -1
        elif kind == "trend_any":   # كل شمعة فجهة الاتجاه
            if c[i] > ema[i] and c[i] > o[i]: s[i] = 1
            if c[i] < ema[i] and c[i] < o[i]: s[i] = -1
    return s
def run(d, f, sig, sl, tp, cp, cd=3, maxbars=200):
    h, l, c = d.high.values, d.low.values, d.close.values; atr = f[0]; out = []; i = 60; n = len(d)
    while i < n - 2:
        s = sig[i]
        if not s: i += 1; continue
        e = c[i]; st = e - s*sl*atr[i]; t = e + s*tp*atr[i]; res = None; j = i + 1
        while j < min(n, i + maxbars):
            if (s == 1 and l[j] <= st) or (s == -1 and h[j] >= st): res = (st - e)*s; break
            if (s == 1 and h[j] >= t) or (s == -1 and l[j] <= t): res = (t - e)*s; break
            j += 1
        if res is None: res = (c[min(j, n-1)] - e)*s
        out.append(res - e*cp); i = j + cd
    return out
rows = []
for name, iv, per in (("5m/59d", "5m", "59d"), ("15m/59d", "15m", "59d"), ("1h/730d", "1h", "730d")):
    d = load(iv, per); f = feats(d); print(name, "rows", len(d))
    for kind in ("pullback", "meanrev", "trend_any"):
        sig = entries(kind, d, f)
        for sl, tp, cp in itertools.product((2.0, 3.0, 5.0), (0.3, 0.5, 1.0), (0.0002, 0.0005)):
            t = run(d, f, sig, sl, tp, cp)
            if len(t) < 30: continue
            w = 100*sum(x > 0 for x in t)/len(t); h2 = len(t)//2
            rows.append((name, kind, sl, tp, cp, len(t), w, sum(t), sum(t[:h2]), sum(t[h2:])))
            print(f"{name} {kind} sl={sl} tp={tp} cost={cp*100:.2f}%: n={len(t)} win%={w:.0f} total={sum(t):+.0f} h1={sum(t[:h2]):+.0f} h2={sum(t[h2:]):+.0f}")
print("=== win>=80 و ربح موجب فالنصفين ===")
for r in rows:
    if r[6] >= 80 and r[8] > 0 and r[9] > 0: print(r)
print("=== أعلى نسبة ربح ===")
for r in sorted(rows, key=lambda r: -r[6])[:8]: print(r)
