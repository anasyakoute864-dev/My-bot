"""9:45 نيويورك: السعر فوق افتتاح 9:30 = شراء، تحت = بيع. إغلاق 16:00. مع/بلا ستوب. 5د، 59 يوم."""
import yfinance as yf, pandas as pd, numpy as np
def load(sym):
    d = yf.download(sym, interval="5m", period="59d", auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy()
    d.index = (d.index.tz_localize("UTC") if d.index.tz is None else d.index).tz_convert("America/New_York")
    d.columns = [c.lower() for c in d.columns]; return d
for sym, cost in (("NQ=F", 1.0), ("ES=F", 0.5), ("GC=F", 0.5)):
    d = load(sym)
    for stop_mode in ("none", "open", "0.5pct", "1pct"):
        out = []
        for day, g in d.groupby(d.index.date):
            if pd.Timestamp(day).weekday() >= 5: continue
            a = g.between_time("09:30", "09:44"); rest = g.between_time("09:45", "15:55")
            if len(a) < 3 or len(rest) < 20: continue
            o = a.iloc[0].open; e = a.iloc[-1].close
            side = 1 if e > o else -1 if e < o else 0
            if not side: continue
            sl = None if stop_mode == "none" else o if stop_mode == "open" else e * (1 - side * (0.005 if stop_mode == "0.5pct" else 0.01))
            res = None
            for _, b in rest.iterrows():
                if sl is not None and ((side == 1 and b.low <= sl) or (side == -1 and b.high >= sl)): res = (sl - e) * side; break
            if res is None: res = (rest.iloc[-1].close - e) * side
            out.append(res - cost)
        if len(out) < 10: continue
        h = len(out) // 2; eq = np.cumsum(out); dd = (np.maximum.accumulate(eq) - eq).max()
        print(f"{sym} stop={stop_mode}: n={len(out)} win%={100*sum(x>0 for x in out)/len(out):.0f} total={sum(out):+.0f} avg={np.mean(out):+.1f} h1={sum(out[:h]):+.0f} h2={sum(out[h:]):+.0f} maxDD={dd:.0f} worst={min(out):.0f}")
