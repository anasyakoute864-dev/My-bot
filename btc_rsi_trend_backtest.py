"""BTC التشبع (RSI) + فلتر اتجاه: ما نبيعوش إلا السعر بعيد فوق EMA200 (سوق صاعد قوي)، وما نشريوش إلا بعيد تحتو. المسافة بالـATR."""
import yfinance as yf, pandas as pd, numpy as np, itertools
def load(iv, per):
    d = yf.download("BTC-USD", interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]; return d.reset_index().rename(columns={"index": "dt", "Datetime": "dt"})
def prep(d):
    c, h, l = d.close, d.high, d.low; pc = c.shift(1)
    d["atr"] = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    dl = c.diff(); up = dl.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-dl.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    d["rsi"] = 100 - 100 / (1 + up / dn); d["ema"] = c.ewm(span=200, adjust=False).mean(); d["dist"] = (c - d.ema) / d.atr
    return d
def run(d, lo, sl, tp, k, cp, cd=3, maxbars=150):
    c, o, h, l = (d[x].values for x in ("close", "open", "high", "low")); rsi, atr, dist = d.rsi.values, d.atr.values, d.dist.values; dt = d.dt.values
    out = []; i = 210; n = len(d)
    while i < n - 2:
        s = 0
        if not np.isnan(rsi[i-1]) and not np.isnan(atr[i]):
            if rsi[i-1] <= lo and c[i] > o[i] and c[i] > c[i-1] and (k is None or dist[i] > -k): s = 1
            if rsi[i-1] >= 100 - lo and c[i] < o[i] and c[i] < c[i-1] and (k is None or dist[i] < k): s = -1
        if not s: i += 1; continue
        e = c[i]; st = e - s*sl*atr[i]; t = e + s*tp*atr[i]; res = None; j = i + 1
        while j < min(n, i + maxbars):
            if (s == 1 and l[j] <= st) or (s == -1 and h[j] >= st): res = (st - e)*s; break
            if (s == 1 and h[j] >= t) or (s == -1 and l[j] <= t): res = (t - e)*s; break
            j += 1
        if res is None: res = (c[min(j, n-1)] - e)*s
        out.append((dt[i], res - e*cp)); i = j + cd
    return out
for name, iv in (("5m/59d", "5m"), ("15m/59d", "15m")):
    d = prep(load(iv, "59d")); print(name, "rows", len(d), "last", d.dt.iloc[-1])
    last7 = pd.Timestamp(d.dt.iloc[-1]) - pd.Timedelta(days=7)
    for k, lo in itertools.product((None, 8, 5, 3), (20,)):
        for cp in (0.0002, 0.0005):
            t = run(d, lo, 2.5, 1.0, k, cp)
            if len(t) < 10: print(f"{name} k={k} cost={cp*100:.2f}% n={len(t)}"); continue
            v = [x[1] for x in t]; h2 = len(v)//2; w = [x for x in v if x > 0]; ls = [x for x in v if x < 0]
            l7 = [x[1] for x in t if (pd.Timestamp(x[0]).tz_localize(None) if pd.Timestamp(x[0]).tzinfo is None else pd.Timestamp(x[0]).tz_convert(None)) >= (last7.tz_localize(None) if last7.tzinfo is None else last7.tz_convert(None))]
            print(f"{name} filter_k={k} cost={cp*100:.2f}%: n={len(v)} win%={100*len(w)/len(v):.0f} total={sum(v):+.0f} h1={sum(v[:h2]):+.0f} h2={sum(v[h2:]):+.0f} | آخر7أيام n={len(l7)} total={sum(l7):+.0f} | avgW={np.mean(w):.0f} avgL={np.mean(ls) if ls else 0:.0f}")
