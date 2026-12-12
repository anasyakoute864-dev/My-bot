"""BTC: 3 استراتيجيات فوليم: A كسر بفوليم (RVOL)، B رجعة لـVWAP مع الاتجاه، C عكس بعد قمة فوليم (VWAP bands). ستوب/هدف ATR، تكلفة % ذهاب وإياب."""
import yfinance as yf, pandas as pd, numpy as np, itertools
def load(iv, per):
    d = yf.download("BTC-USD", interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]
    d.index = pd.to_datetime(d.index, utc=True); return d
def prep(d):
    d = d.copy(); tp = (d.high + d.low + d.close) / 3; day = d.index.date
    pv = (tp * d.volume).groupby(day).cumsum(); vv = d.volume.groupby(day).cumsum().replace(0, np.nan)
    d["vwap"] = pv / vv
    dev = (tp - d.vwap); d["sd"] = np.sqrt((dev**2 * d.volume).groupby(day).cumsum() / vv)
    d["rvol"] = d.volume / d.volume.rolling(20).mean().shift(1)
    pc = d.close.shift(1); d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    d["ema"] = d.close.ewm(span=50, adjust=False).mean()
    d["hh"] = d.high.rolling(10).max().shift(1); d["ll"] = d.low.rolling(10).min().shift(1)
    d["body"] = (d.close - d.open).abs() / (d.high - d.low).replace(0, np.nan)
    d["pos"] = (d.close - d.low) / (d.high - d.low).replace(0, np.nan)
    return d.reset_index(drop=True)
def signal(d, i, kind, rv):
    r = d.iloc[i]
    if np.isnan(r.atr) or np.isnan(r.rvol) or np.isnan(r.vwap) or r.volume <= 0: return 0
    if kind == "A":
        if r.rvol >= rv and r.body >= 0.5:
            if r.close > r.open and r.close > r.hh and r.close > r.vwap: return 1
            if r.close < r.open and r.close < r.ll and r.close < r.vwap: return -1
    elif kind == "B":
        p = d.iloc[i-1]
        if r.close > r.vwap and r.close > r.ema and p.low <= p.vwap + 0.2*p.atr and r.close > r.open and r.rvol >= rv: return 1
        if r.close < r.vwap and r.close < r.ema and p.high >= p.vwap - 0.2*p.atr and r.close < r.open and r.rvol >= rv: return -1
    elif kind == "C":
        if r.rvol >= rv and not np.isnan(r.sd) and r.sd > 0:
            if r.low < r.vwap - 2*r.sd and r.pos > 0.6: return 1
            if r.high > r.vwap + 2*r.sd and r.pos < 0.4: return -1
    return 0
def run(d, kind, rv, sl, tp, cp, cd=3):
    h, l, c = d.high.values, d.low.values, d.close.values; out = []; i = 60; n = len(d)
    while i < n - 2:
        s = signal(d, i, kind, rv)
        if not s: i += 1; continue
        a = d.atr.iloc[i]; e = c[i]; st = e - s*sl*a; t = e + s*tp*a; res = None; j = i + 1
        while j < n:
            if (s == 1 and l[j] <= st) or (s == -1 and h[j] >= st): res = (st - e)*s; break
            if (s == 1 and h[j] >= t) or (s == -1 and l[j] <= t): res = (t - e)*s; break
            j += 1
        if res is None: res = (c[-1] - e)*s
        out.append(res - e*cp); i = j + cd
    return out
for name, iv, per in (("5m/59d", "5m", "59d"), ("1m/7d", "1m", "7d")):
    d = prep(load(iv, per)); print(name, "rows", len(d), "vol>0 %", round(100*(d.volume>0).mean()))
    for kind, rv, sl, tp, cp in itertools.product("ABC", (1.5, 2.5), (1.0, 2.0), (1.5, 3.0), (0.0002, 0.0005)):
        t = run(d, kind, rv, sl, tp, cp)
        if len(t) < 20: continue
        h = len(t)//2
        print(f"{name} {kind} rvol>={rv} sl={sl} tp={tp} cost={cp*100:.2f}%: n={len(t)} win%={100*sum(x>0 for x in t)/len(t):.0f} total={sum(t):+.0f} h1={sum(t[:h]):+.0f} h2={sum(t[h:]):+.0f}")
