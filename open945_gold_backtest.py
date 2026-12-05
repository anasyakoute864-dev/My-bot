"""الذهب GC=F: 9:45 فوق/تحت افتتاح 9:30 -> شراء/بيع. أوقات خروج وستوبات مختلفة. 5د، 59 يوم، تكلفة 0.5."""
import yfinance as yf, pandas as pd, numpy as np
d = yf.download("GC=F", interval="5m", period="59d", auto_adjust=False, progress=False)
if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
d = d.dropna(subset=["Close"]).copy()
d.index = (d.index.tz_localize("UTC") if d.index.tz is None else d.index).tz_convert("America/New_York")
d.columns = [c.lower() for c in d.columns]
days = [(day, g) for day, g in d.groupby(d.index.date) if pd.Timestamp(day).weekday() < 5]
for exit_t in ("11:00", "13:25", "15:55", "16:55"):
    for stop in ("none", "open", "15", "25", "40"):
        out = []
        for day, g in days:
            a = g.between_time("09:30", "09:44"); rest = g.between_time("09:45", exit_t)
            if len(a) < 3 or len(rest) < 5: continue
            o = a.iloc[0].open; e = a.iloc[-1].close; side = 1 if e > o else -1 if e < o else 0
            if not side: continue
            sl = None if stop == "none" else o if stop == "open" else e - side * float(stop)
            res = None
            for _, b in rest.iterrows():
                if sl is not None and ((side == 1 and b.low <= sl) or (side == -1 and b.high >= sl)): res = (sl - e) * side; break
            if res is None: res = (rest.iloc[-1].close - e) * side
            out.append(res - 0.5)
        if len(out) < 10: continue
        h = len(out) // 2; eq = np.cumsum(out); dd = (np.maximum.accumulate(eq) - eq).max()
        print(f"GOLD exit={exit_t} stop={stop}: n={len(out)} win%={100*sum(x>0 for x in out)/len(out):.0f} total={sum(out):+.0f} avg={np.mean(out):+.1f} h1={sum(out[:h]):+.0f} h2={sum(out[h:]):+.0f} maxDD={dd:.0f} worst={min(out):.0f}")
