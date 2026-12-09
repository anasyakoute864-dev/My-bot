"""ترند + تكديس + انقلاب عند الكسر + تأكيد الشمعة. 1د (8 أيام) و 5د (59 يوم)، 24/24. كل وحدة = 0.01 لوت، تكلفة 0.5/وحدة."""
import yfinance as yf, pandas as pd, numpy as np, itertools
COST = 0.5
def load(iv, per):
    d = yf.download("GC=F", interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]; return d.reset_index(drop=True)

def run(d, fast, slow, N, stop_atr, add_atr, maxu, body_min):
    c, h, l, o = d.close.values, d.high.values, d.low.values, d.open.values
    pc = np.r_[c[0], c[:-1]]
    atr = pd.Series(np.maximum.reduce([h - l, abs(h - pc), abs(l - pc)])).rolling(14).mean().values
    ef = d.close.ewm(span=fast, adjust=False).mean().values; es = d.close.ewm(span=slow, adjust=False).mean().values
    hiN = pd.Series(h).rolling(N).max().shift(1).values; loN = pd.Series(l).rolling(N).min().shift(1).values
    rng = np.where(h - l > 0, h - l, np.nan); body = abs(c - o) / rng
    units, side, out = [], 0, []
    for i in range(max(slow, N) + 20, len(d)):
        a = atr[i]
        if np.isnan(a): continue
        # ستوبات الوحدات (ستوب أول)
        for u in units[:]:
            if (side == 1 and l[i] <= u[1]) or (side == -1 and h[i] >= u[1]):
                out.append((u[1] - u[0]) * side - COST); units.remove(u)
        if not units: side = 0
        # انقلاب: إغلاق عكس الترند (EMA سريع قطع البطيء + إغلاق تحت/فوق البطيء)
        flip = (side == 1 and ef[i] < es[i] and c[i] < es[i]) or (side == -1 and ef[i] > es[i] and c[i] > es[i])
        if flip:
            for u in units: out.append((c[i] - u[0]) * side - COST)
            units, side = [], 0
        up = ef[i] > es[i] and c[i] > es[i]; dn = ef[i] < es[i] and c[i] < es[i]
        conf_up = c[i] > hiN[i] and c[i] > o[i] and body[i] >= body_min
        conf_dn = c[i] < loN[i] and c[i] < o[i] and body[i] >= body_min
        if side == 0:
            if up and conf_up: side = 1
            elif dn and conf_dn: side = -1
            if side: units.append((c[i], c[i] - side * stop_atr * a))
        else:
            last = units[-1][0]
            if len(units) < maxu and (c[i] - last) * side >= add_atr * a:
                units.append((c[i], c[i] - side * stop_atr * a))
                # نرفعو ستوب الوحدات القديمة لمستوى الأخيرة (ترايلينغ)
                units = [(u[0], (max(u[1], c[i] - side * stop_atr * a) if side == 1 else min(u[1], c[i] - side * stop_atr * a))) for u in units]
            elif len(units) >= 1 and side:
                for k, u in enumerate(units):    # ترايلينغ عام
                    ns = c[i] - side * stop_atr * a
                    if (side == 1 and ns > u[1]) or (side == -1 and ns < u[1]): units[k] = (u[0], ns)
    for u in units: out.append((c[-1] - u[0]) * side - COST)
    return out

for name, iv, per in (("1m/8d", "1m", "8d"), ("5m/59d", "5m", "59d")):
    d = load(iv, per); print(name, "rows", len(d))
    for fast, slow, N, st, ad, mu, bm in itertools.product((20,), (50,), (10, 20), (1.5, 3.0), (1.0,), (1, 3, 5), (0.5,)):
        t = run(d, fast, slow, N, st, ad, mu, bm)
        if len(t) < 10: print(f"{name} N={N} stop={st}ATR maxU={mu}: n={len(t)}"); continue
        h = len(t) // 2; eq = np.cumsum(t); dd = (np.maximum.accumulate(eq) - eq).max()
        print(f"{name} N={N} stop={st}ATR maxU={mu}: وحدات={len(t)} win%={100*sum(x>0 for x in t)/len(t):.0f} total={sum(t):+.0f} h1={sum(t[:h]):+.0f} h2={sum(t[h:]):+.0f} maxDD={dd:.0f} worst={min(t):.0f}")
