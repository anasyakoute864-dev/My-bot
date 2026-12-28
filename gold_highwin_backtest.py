"""بحث عن استراتيجية ذهب بنسبة ربح عالية: 1h/730 يوم، تكلفة واقعية، قسمة لنصفين، ستوب قبل الهدف فنفس الشمعة."""
import yfinance as yf, pandas as pd, numpy as np, itertools, os
COST = float(os.getenv("COST", "0.5"))   # $ لكل صفقة (سبريد+سلبياج) على 1 أونصة
d = yf.download("GC=F", period="730d", interval="1h", progress=False, auto_adjust=True)
d.columns = [c[0] if isinstance(c, tuple) else c for c in d.columns]; d = d.dropna()
print("bars", len(d), d.index[0], d.index[-1])
o, h, l, c = (d[k].values for k in ("Open", "High", "Low", "Close")); n = len(d)
pc = d.Close.shift(1); tr = pd.concat([d.High-d.Low, (d.High-pc).abs(), (d.Low-pc).abs()], axis=1).max(axis=1)
atr = tr.rolling(14).mean().values
dl = d.Close.diff(); up = dl.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-dl.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
rsi = (100 - 100/(1+up/dn)).values
ma = d.Close.rolling(20).mean(); sd = d.Close.rolling(20).std(); bu = (ma+2*sd).values; bl = (ma-2*sd).values
e50 = d.Close.ewm(span=50, adjust=False).mean().values; e200 = d.Close.ewm(span=200, adjust=False).mean().values
hrs = d.index.tz_convert("America/New_York").hour.values if d.index.tz is not None else d.index.hour.values
def sigs(name):
    s = np.zeros(n, int)
    for i in range(210, n-1):
        if name.startswith("rsi"):
            lo = int(name[3:5]); hi = 100-lo
            if rsi[i-1] <= lo and c[i] > o[i] and c[i] > c[i-1]: s[i] = 1
            elif rsi[i-1] >= hi and c[i] < o[i] and c[i] < c[i-1]: s[i] = -1
        elif name == "boll":
            if c[i-1] < bl[i-1] and c[i] > bl[i] : s[i] = 1
            elif c[i-1] > bu[i-1] and c[i] < bu[i]: s[i] = -1
        elif name == "pull":   # تراجع فاتجاه EMA50>EMA200
            if e50[i] > e200[i] and rsi[i-1] < 35 and c[i] > o[i]: s[i] = 1
            elif e50[i] < e200[i] and rsi[i-1] > 65 and c[i] < o[i]: s[i] = -1
        elif name == "pullses":  # نفس التراجع فسيشن لندن/نيويورك فقط
            if 3 <= hrs[i] <= 12:
                if e50[i] > e200[i] and rsi[i-1] < 35 and c[i] > o[i]: s[i] = 1
                elif e50[i] < e200[i] and rsi[i-1] > 65 and c[i] < o[i]: s[i] = -1
    return s
def run(s, slk, tpk, maxb=48):
    res = []; busy = 0
    for i in np.nonzero(s)[0]:
        if i < busy or i+1 >= n or np.isnan(atr[i]): continue
        side = s[i]; e = o[i+1]; sl = e - side*slk*atr[i]; tp = e + side*tpk*atr[i]; out = None
        for j in range(i+1, min(n, i+1+maxb)):
            hit_sl = l[j] <= sl if side == 1 else h[j] >= sl
            hit_tp = h[j] >= tp if side == 1 else l[j] <= tp
            if hit_sl: out = -slk*atr[i]; break
            if hit_tp: out = tpk*atr[i]; break
        if out is None: j = min(n-1, i+maxb); out = side*(c[j]-e)
        res.append((i, out-COST)); busy = j+1
    return res
rows = []
for name in ("rsi20", "rsi25", "rsi30", "boll", "pull", "pullses"):
    s = sigs(name)
    for slk, tpk in [(1,1),(2,1),(3,1),(4,1),(2,2),(1,2),(1.5,3),(3,0.5)]:
        r = run(s, slk, tpk)
        if len(r) < 30: continue
        pnl = np.array([x[1] for x in r]); idx = np.array([x[0] for x in r]); half = n//2
        rows.append(dict(strat=name, sl=slk, tp=tpk, n=len(r), win=round((pnl>0).mean()*100,1), net=round(pnl.sum()), avg=round(pnl.mean(),2),
                         h1=round(pnl[idx<half].sum()), h2=round(pnl[idx>=half].sum())))
R = pd.DataFrame(rows).sort_values("net", ascending=False)
pd.set_option("display.width", 200); pd.set_option("display.max_rows", 200)
print(f"COST {COST}$ | break-even win% = SL/(SL+TP)")
print(R.to_string(index=False))
print("\n== win>=80% ==\n", R[R.win >= 80].to_string(index=False))
print("\n== رابحة فالنصفين و n>=60 ==\n", R[(R.h1 > 0) & (R.h2 > 0) & (R.n >= 60)].to_string(index=False))
