"""ICT CRT + Turtle Soup + CISD (فيديو @ict.crt12). مجال 8:00-9:00 ET، سحب سيولة 9:00-11:00، تأكيد CISD على 5د.
نسخة 5د (60 يوم) ونسخة 1h تقريبية (730 يوم). رموز: NQ=F (ناسداك) و GC=F (الذهب). التكلفة بالنقاط: NQ 1.0 / GC 0.5."""
import yfinance as yf, pandas as pd, numpy as np

def load(sym, iv, per):
    d = yf.download(sym, interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy()
    d.index = (d.index.tz_localize("UTC") if d.index.tz is None else d.index).tz_convert("America/New_York")
    d.columns = [c.lower() for c in d.columns]
    return d

def trade(bars, side, entry, sl, rr, cost):
    risk = abs(entry - sl)
    tp = entry + side * risk * rr
    for _, b in bars.iterrows():
        if (side == 1 and b.low <= sl) or (side == -1 and b.high >= sl): return -risk - cost
        if (side == 1 and b.high >= tp) or (side == -1 and b.low <= tp): return risk * rr - cost
    return (bars.close.iloc[-1] - entry) * side - cost if len(bars) else 0

def run5(sym, cost, rr, cisd_fn=None):
    d = load(sym, "5m", "59d"); out = []
    for day, g in d.groupby(d.index.date):
        r = g.between_time("08:00", "08:59")
        w = g.between_time("09:00", "11:00")
        if len(r) < 8 or len(w) < 10: continue
        hi8, lo8 = r.high.max(), r.low.min()
        done = False
        for side in (-1, 1):
            if done: break
            ext = None; start = None
            for k in range(len(w)):
                b = w.iloc[k]
                swept = b.high > hi8 if side == -1 else b.low < lo8
                if swept and ext is None:
                    ext = b.high if side == -1 else b.low
                if ext is not None:
                    ext = max(ext, b.high) if side == -1 else min(ext, b.low)
                    # CISD: إغلاق تحت/فوق أول open ديال السلسلة الأخيرة ديال الشموع فاتجاه السحب
                    j = k; 
                    while j - 1 >= 0 and ((w.iloc[j].close > w.iloc[j].open) if side == -1 else (w.iloc[j].close < w.iloc[j].open)): j -= 1
                    # j = أول شمعة ماشي فاتجاه السحب؛ السلسلة كتبدا من j+1 (إلا كان b نفسها فاتجاه الاتجاه الآخر نقيسو من آخر سلسلة)
                    kk = k
                    while kk >= 0 and not ((w.iloc[kk].close > w.iloc[kk].open) if side == -1 else (w.iloc[kk].close < w.iloc[kk].open)): kk -= 1
                    if kk < 0: continue
                    s = kk
                    while s - 1 >= 0 and ((w.iloc[s-1].close > w.iloc[s-1].open) if side == -1 else (w.iloc[s-1].close < w.iloc[s-1].open)): s -= 1
                    lvl = w.iloc[s].open
                    if (side == -1 and b.close < lvl) or (side == 1 and b.close > lvl):
                        entry = b.close; sl = ext
                        if abs(entry - sl) <= 0 or abs(entry - sl) > 1.5 * (hi8 - lo8) + 1e-9: ext = None; continue
                        rest = g.iloc[g.index.get_loc(w.index[k]) + 1: ].between_time("00:00", "16:00")
                        out.append((trade(rest, side, entry, sl, rr, cost), day)); done = True; break
    return out

def run1h(sym, cost, rr):
    d = load(sym, "1h", "729d"); out = []
    for day, g in d.groupby(d.index.date):
        a = g[g.index.hour == 8]; b = g[g.index.hour == 9]
        if len(a) != 1 or len(b) != 1: continue
        a, b = a.iloc[0], b.iloc[0]
        rest = g[g.index.hour >= 10]
        rest = rest[rest.index.hour <= 15]
        if b.high > a.high and b.close < a.high: side, entry, sl = -1, b.close, b.high
        elif b.low < a.low and b.close > a.low: side, entry, sl = 1, b.close, b.low
        else: continue
        if abs(entry - sl) <= 0 or abs(entry - sl) > 2 * (a.high - a.low): continue
        out.append((trade(rest, side, entry, sl, rr, cost), day))
    return out

def rep(name, t):
    v = [x[0] for x in t]
    if len(v) < 5: print(f"{name}: n={len(v)} (قليل)"); return
    q = max(1, len(v) // 2)
    print(f"{name}: n={len(v)} win%={100*sum(x>0 for x in v)/len(v):.0f} total={sum(v):+.0f} avg={sum(v)/len(v):+.1f} half1={sum(v[:q]):+.0f} half2={sum(v[q:]):+.0f}")

for sym, cost in (("NQ=F", 1.0), ("GC=F", 0.5)):
    for rr in (1.0, 2.0, 3.0):
        rep(f"{sym} 5m CISD rr={rr}", run5(sym, cost, rr))
        rep(f"{sym} 1h-proxy rr={rr}", run1h(sym, cost, rr))
