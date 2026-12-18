import yfinance as yf, pandas as pd, itertools
from ans2_core import find, simulate
def load(sym, iv, per):
    d = yf.download(sym, interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]; return d.reset_index(drop=True)
sets = (("GC=F 5m", "GC=F", "5m", "59d", lambda e: 0.5), ("GC=F 15m", "GC=F", "15m", "59d", lambda e: 0.5),
        ("BTC 5m", "BTC-USD", "5m", "59d", lambda e: e * 0.0002), ("BTC 15m", "BTC-USD", "15m", "59d", lambda e: e * 0.0002))
for name, sym, iv, per, cost in sets:
    d = load(sym, iv, per); print(name, "rows", len(d))
    for lb, mrr, rb in itertools.product((40, 80), (0.5, 0.8, 1.0, 1.5), (0.4, 0.6)):
        sg = find(d, lookback=lb, min_rr=mrr, react_body=rb); t = simulate(d, sg, cost)
        if len(t) < 6: print(f"{name} lb={lb} minRR={mrr} body={rb}: n={len(t)}"); continue
        h2 = len(t) // 2
        print(f"{name} lb={lb} minRR={mrr} body={rb}: n={len(t)} win%={100*sum(x>0 for x in t)/len(t):.0f} total={sum(t):+.1f} h1={sum(t[:h2]):+.1f} h2={sum(t[h2:]):+.1f}")
