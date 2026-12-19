"""BTC: تشبع بيعي/شرائي (RSI) + شمعة تأكيد (+ اختياري فوليم) -> دخول عكسي. ستوب/هدف ATR، تكلفة % ذهاب وإياب."""
import yfinance as yf, pandas as pd, numpy as np, itertools
def load(iv, per):
    d = yf.download("BTC-USD", interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]; return d.reset_index(drop=True)
def prep(d):
    c, h, l = d.close, d.high, d.low; pc = c.shift(1)
    d["atr"] = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    dl = c.diff(); up = dl.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-dl.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    d["rsi"] = 100 - 100 / (1 + up / dn)
    d["rvol"] = d.volume / d.volume.rolling(20).mean().shift(1)
    d["ema"] = c.ewm(span=200, adjust=False).mean()
    return d
def run(d, lo, sl, tp, cp, use_vol, trend, cd=3, maxbars=150):
    c, o, h, l = (d[x].values for x in ("close", "open", "high", "low")); rsi, atr, rv, ema = d.rsi.values, d.atr.values, d.rvol.values, d.ema.values
    out = []; i = 210; n = len(d)
    while i < n - 2:
        s = 0
        if not np.isnan(rsi[i-1]) and not np.isnan(atr[i]):
            vol_ok = (not use_vol) or (not np.isnan(rv[i-1]) and d.volume.values[i-1] > 0 and rv[i-1] >= 1.5)
            if rsi[i-1] <= lo and c[i] > o[i] and c[i] > c[i-1] and vol_ok and (not trend or c[i] > ema[i] * 0.97): s = 1
            if rsi[i-1] >= 100 - lo and c[i] < o[i] and c[i] < c[i-1] and vol_ok and (not trend or c[i] < ema[i] * 1.03): s = -1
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
    d = prep(load(iv, per)); print(name, "rows", len(d), "vol>0 %", round(100*(d.volume > 0).mean()))
    for lo, sl, tp, uv, tr, cp in itertools.product((20, 25, 30), (1.5, 2.5), (1.0, 1.5, 2.5), (False, True), (False,), (0.0002, 0.0005)):
        t = run(d, lo, sl, tp, cp, uv, tr)
        if len(t) < 25: continue
        h2 = len(t)//2; w = 100*sum(x > 0 for x in t)/len(t)
        rows.append((name, lo, sl, tp, uv, cp, len(t), round(w), round(sum(t)), round(sum(t[:h2])), round(sum(t[h2:]))))
        print(f"{name} rsi<={lo}/>={100-lo} sl={sl} tp={tp} vol={uv} cost={cp*100:.2f}%: n={len(t)} win%={w:.0f} total={sum(t):+.0f} h1={sum(t[:h2]):+.0f} h2={sum(t[h2:]):+.0f}")
print("=== موجب فالنصفين وبتكلفة 0.05% ===")
for r in rows:
    if r[5] == 0.0005 and r[8] > 0 and r[9] > 0 and r[10] > 0: print(r)
print("=== موجب فالنصفين بتكلفة 0.02% ===")
for r in rows:
    if r[5] == 0.0002 and r[8] > 0 and r[9] > 0 and r[10] > 0: print(r)
