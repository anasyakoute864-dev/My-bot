"""سكالب 1د على BTC-USD: نفس منطق M1ScalperEA (كسر N شموع + جسم >= BodyMin + EMA20/50)، صفقة وحدة، ستوب/هدف ATR، تكلفة = نسبة من السعر (0.02% و0.05% ذهاب وإياب)."""
import yfinance as yf, pandas as pd, numpy as np, itertools
def load(iv, per):
    d = yf.download("BTC-USD", interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]; return d.reset_index(drop=True)
def run(d, N, bm, trend, sl, tp, cost_pct, cd=3):
    c, h, l, o = (d[x].values for x in ("close", "high", "low", "open")); pc = np.r_[c[0], c[:-1]]
    atr = pd.Series(np.maximum.reduce([h - l, abs(h - pc), abs(l - pc)])).rolling(14).mean().values
    ef = d.close.ewm(span=20, adjust=False).mean().values; es = d.close.ewm(span=50, adjust=False).mean().values
    hh = pd.Series(h).rolling(N).max().shift(1).values; ll = pd.Series(l).rolling(N).min().shift(1).values
    body = abs(c - o) / np.where(h - l > 0, h - l, np.nan)
    out, i, n = [], 60, len(d)
    while i < n - 2:
        a = atr[i]
        if np.isnan(a) or np.isnan(body[i]) or body[i] < bm: i += 1; continue
        up = (ef[i] > es[i] and c[i] > es[i]) if trend else True; dn = (ef[i] < es[i] and c[i] < es[i]) if trend else True
        side = 1 if (c[i] > o[i] and c[i] > hh[i] and up) else -1 if (c[i] < o[i] and c[i] < ll[i] and dn) else 0
        if not side: i += 1; continue
        e = c[i]; s = e - side * sl * a; t = e + side * tp * a; res = None; j = i + 1
        while j < n:
            if (side == 1 and l[j] <= s) or (side == -1 and h[j] >= s): res = (s - e) * side; break
            if (side == 1 and h[j] >= t) or (side == -1 and l[j] <= t): res = (t - e) * side; break
            j += 1
        if res is None: res = (c[-1] - e) * side
        out.append(res - e * cost_pct); i = j + cd
    return out
for name, iv, per in (("1m/7d", "1m", "7d"), ("5m/59d", "5m", "59d")):
    d = load(iv, per); print(name, "rows", len(d), "price", round(float(d.close.iloc[-1])))
    for N, bm, tr, sl, tp, cp in itertools.product((10, 20), (0.6,), (True, False), (1.5, 3.0), (2.0, 3.0), (0.0002, 0.0005)):
        t = run(d, N, bm, tr, sl, tp, cp)
        if len(t) < 15: continue
        h = len(t) // 2
        print(f"{name} N={N} trend={tr} sl={sl} tp={tp} cost={cp*100:.2f}%: n={len(t)} win%={100*sum(x>0 for x in t)/len(t):.0f} total={sum(t):+.0f}$ (بـ1 BTC) h1={sum(t[:h]):+.0f} h2={sum(t[h:]):+.0f}")
