"""9:45 فوق/تحت الافتتاح + هدف = القمة/القاع السابق. تعريفات: PD = أعلى/أدنى اليوم السابق (9:30-16:00)، ON = أعلى/أدنى الليل (18:00-9:30)، PW = أعلى/أدنى آخر 3 ساعات (6:30-9:30). خروج وقتي 16:00. 5د، 59 يوم."""
import yfinance as yf, pandas as pd, numpy as np
def load(sym):
    d = yf.download(sym, interval="5m", period="59d", auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy()
    d.index = (d.index.tz_localize("UTC") if d.index.tz is None else d.index).tz_convert("America/New_York")
    d.columns = [c.lower() for c in d.columns]; return d
for sym, cost, spts in (("NQ=F", 1.0, (0, 60, 120)), ("GC=F", 0.5, (0, 40))):
    d = load(sym); dates = sorted({x for x in d.index.date if pd.Timestamp(x).weekday() < 5})
    for tdef in ("none", "PD", "ON", "PW"):
        for stop in spts:
            out = []
            for i, day in enumerate(dates):
                if i == 0: continue
                g = d[d.index.date == day]
                a = g.between_time("09:30", "09:44"); rest = g.between_time("09:45", "15:55")
                if len(a) < 3 or len(rest) < 20: continue
                o = a.iloc[0].open; e = a.iloc[-1].close; side = 1 if e > o else -1 if e < o else 0
                if not side: continue
                prev = d[d.index.date == dates[i - 1]].between_time("09:30", "15:59")
                on = d[(d.index >= pd.Timestamp(f"{dates[i-1]} 18:00", tz="America/New_York")) & (d.index < pd.Timestamp(f"{day} 09:30", tz="America/New_York"))]
                pw = g.between_time("06:30", "09:29")
                ref = {"PD": prev, "ON": on, "PW": pw}.get(tdef)
                tp = None
                if ref is not None and len(ref):
                    lvl = ref.high.max() if side == 1 else ref.low.min()
                    if (lvl - e) * side > 0: tp = lvl
                    else: continue    # الهدف خلف السعر: ما كاينش setup
                sl = e - side * stop if stop else None
                res = None
                for _, b in rest.iterrows():
                    if sl is not None and ((side == 1 and b.low <= sl) or (side == -1 and b.high >= sl)): res = (sl - e) * side; break
                    if tp is not None and ((side == 1 and b.high >= tp) or (side == -1 and b.low <= tp)): res = (tp - e) * side; break
                if res is None: res = (rest.iloc[-1].close - e) * side
                out.append(res - cost)
            if len(out) < 8: print(f"{sym} target={tdef} stop={stop}: n={len(out)}"); continue
            h = len(out) // 2; eq = np.cumsum(out); dd = (np.maximum.accumulate(eq) - eq).max()
            print(f"{sym} target={tdef} stop={stop}: n={len(out)} win%={100*sum(x>0 for x in out)/len(out):.0f} total={sum(out):+.0f} avg={np.mean(out):+.1f} h1={sum(out[:h]):+.0f} h2={sum(out[h:]):+.0f} maxDD={dd:.0f} worst={min(out):.0f}")
