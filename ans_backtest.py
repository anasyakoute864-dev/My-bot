"""ANS: BOS (كسر هيكل بشمعة قوية) + FVG (imbalance) + Order Block. دخول Limit فـ50% ديال FVG، ستوب تحت/فوق OB، هدف RR."""
import yfinance as yf, pandas as pd, numpy as np, itertools, os
def load(sym, iv, per):
    d = yf.download(sym, interval=iv, period=per, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]; return d.reset_index(drop=True)
def run(d, cost, rr, k=3, body_min=0.6, disp=1.0, ob_back=6, valid=24, maxrisk=3.0, trend=False):
    h, l, c, o = (d[x].values for x in ("high", "low", "close", "open")); n = len(d)
    pc = np.r_[c[0], c[:-1]]; atr = pd.Series(np.maximum.reduce([h - l, abs(h - pc), abs(l - pc)])).rolling(14).mean().values
    ema = pd.Series(c).ewm(span=100, adjust=False).mean().values
    sh = sl_ = None; out = []; i = 30; busy_until = 0
    shs = []; sls = []
    while i < n - 2:
        j = i - k
        if j >= k:
            if h[j] == h[j-k:j+k+1].max(): shs.append(h[j])
            if l[j] == l[j-k:j+k+1].min(): sls.append(l[j])
        if i < busy_until or not shs or not sls or np.isnan(atr[i]): i += 1; continue
        rng = h[i] - l[i]
        if rng <= 0 or abs(c[i] - o[i]) / rng < body_min or rng < disp * atr[i]: i += 1; continue
        side = 0
        if c[i] > o[i] and c[i] > shs[-1] and c[i-1] <= shs[-1] and l[i] > h[i-2] and (not trend or c[i] > ema[i]): side = 1
        if c[i] < o[i] and c[i] < sls[-1] and c[i-1] >= sls[-1] and h[i] < l[i-2] and (not trend or c[i] < ema[i]): side = -1
        if not side: i += 1; continue
        ob = None
        for b in range(i - 1, max(i - ob_back, 1), -1):
            if (side == 1 and c[b] < o[b]) or (side == -1 and c[b] > o[b]): ob = b; break
        if ob is None: i += 1; continue
        gap = (h[i-2], l[i]) if side == 1 else (h[i], l[i-2])  # (low edge, high edge) of FVG
        entry = (gap[0] + gap[1]) / 2
        stop = (l[ob] - 0.1 * atr[i]) if side == 1 else (h[ob] + 0.1 * atr[i])
        risk = abs(entry - stop)
        if risk <= 0 or risk > maxrisk * atr[i] or (side == 1 and stop >= entry) or (side == -1 and stop <= entry): i += 1; continue
        tp = entry + side * rr * risk; fill = None
        for j2 in range(i + 1, min(i + 1 + valid, n)):
            if (side == 1 and l[j2] <= stop) or (side == -1 and h[j2] >= stop): break
            if (side == 1 and l[j2] <= entry) or (side == -1 and h[j2] >= entry): fill = j2; break
        if fill is None: i += 1; continue
        res = None; m = fill
        while m < n:
            hs = (side == 1 and l[m] <= stop) or (side == -1 and h[m] >= stop); ht = (side == 1 and h[m] >= tp) or (side == -1 and l[m] <= tp)
            if m == fill: ht = ht and False   # شمعة الدخول: ما نحسبوش الهدف (متحفظ)
            if hs: res = -risk; break
            if ht: res = rr * risk; break
            m += 1
        if res is None: res = (c[-1] - entry) * side; m = n
        out.append(res - (cost(entry))); busy_until = m + 1; i = fill + 1
    return out
if __name__ == "__main__":
    sets = (("GC=F 15m/59d", "GC=F", "15m", "59d", lambda e: 0.5), ("GC=F 5m/59d", "GC=F", "5m", "59d", lambda e: 0.5),
            ("BTC 15m/59d", "BTC-USD", "15m", "59d", lambda e: e * 0.0002), ("BTC 5m/59d", "BTC-USD", "5m", "59d", lambda e: e * 0.0002))
    for name, sym, iv, per, cost in sets:
        d = load(sym, iv, per); print(name, "rows", len(d))
        for rr, tr, disp in itertools.product((1.5, 2.0, 3.0), (False, True), (0.8, 1.2)):
            t = run(d, cost, rr, trend=tr, disp=disp)
            if len(t) < 8: print(f"{name} rr={rr} trend={tr} disp={disp}: n={len(t)}"); continue
            h2 = len(t)//2
            print(f"{name} rr={rr} trend={tr} disp={disp}: n={len(t)} win%={100*sum(x>0 for x in t)/len(t):.0f} total={sum(t):+.1f} h1={sum(t[:h2]):+.1f} h2={sum(t[h2:]):+.1f}")
