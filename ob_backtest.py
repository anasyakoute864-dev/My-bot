"""Order Block على 5د (الذهب GC=F، 59 يوم): منطقة الطلب = آخر شمعة نازلة قبل اندفاع صاعد (>=K×ATR) كيكسر قمة سابقة. أمر Limit فـ OB high / OB mid. SL تحت المنطقة. TP = RR×المخاطرة أو قمة الاندفاع. العكس للبيع. تكلفة 0.5."""
import yfinance as yf, pandas as pd, numpy as np, itertools
d = yf.download("GC=F", interval="5m", period="59d", auto_adjust=False, progress=False)
if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
d = d.dropna(subset=["Close"]).copy(); d.columns = [c.lower() for c in d.columns]
d = d.reset_index(drop=True)
pc = d.close.shift()
d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
H, L, O, C, A = (d[c].values for c in ("high", "low", "open", "close", "atr"))
n = len(d); COST = 0.5

def run(K, entry_mode, rr, wait, tpmode):
    out = []; i = 30
    while i < n - 60:
        a = A[i]
        if np.isnan(a): i += 1; continue
        found = None
        for side in (1, -1):
            # اندفاع فآخر 3 شموع (i-2..i): الحركة >= K×ATR وكيكسر أعلى/أدنى آخر 10 شموع قبلو
            lo3, hi3 = L[i-2:i+1].min(), H[i-2:i+1].max()
            if side == 1 and hi3 - lo3 >= K * a and C[i] > H[i-12:i-2].max() and C[i] > O[i]:
                # آخر شمعة نازلة قبل الاندفاع
                j = i - 2
                while j > i - 12 and C[j] >= O[j]: j -= 1
                if C[j] < O[j] and L[j] <= lo3 + 1e-9: found = (1, j, H[i-2:i+1].max())
            if side == -1 and hi3 - lo3 >= K * a and C[i] < L[i-12:i-2].min() and C[i] < O[i]:
                j = i - 2
                while j > i - 12 and C[j] <= O[j]: j -= 1
                if C[j] > O[j] and H[j] >= hi3 - 1e-9: found = (-1, j, L[i-2:i+1].min())
            if found: break
        if not found: i += 1; continue
        side, j, imp = found
        zh, zl = max(O[j], C[j]), min(O[j], C[j])
        if side == 1:
            lim = zh if entry_mode == "top" else (zh + zl) / 2; sl = L[j] - 0.3 * a
        else:
            lim = zl if entry_mode == "top" else (zh + zl) / 2; sl = H[j] + 0.3 * a
        risk = abs(lim - sl)
        if risk <= 0 or risk > 4 * a: i += 1; continue
        tp = (lim + side * rr * risk) if tpmode == "rr" else imp
        if tpmode != "rr" and abs(tp - lim) < 1.0 * risk: i += 1; continue
        k = i + 1; filled = False; res = None
        while k < min(i + 1 + wait + 120, n):
            if not filled:
                if k > i + wait: break
                if (side == 1 and L[k] <= lim) or (side == -1 and H[k] >= lim):
                    filled = True
                    # نفس الشمعة: ستوب أول
                    if (side == 1 and L[k] <= sl) or (side == -1 and H[k] >= sl): res = -risk; break
            else:
                if (side == 1 and L[k] <= sl) or (side == -1 and H[k] >= sl): res = -risk; break
                if (side == 1 and H[k] >= tp) or (side == -1 and L[k] <= tp): res = abs(tp - lim); break
            k += 1
        if filled:
            if res is None: res = (C[min(k, n-1)] - lim) * side
            out.append(res - COST)
        i = k + 1 if filled else i + 1
    return out

for K, em, rr, wait, tm in itertools.product((2.0, 3.0), ("top", "mid"), (1.0, 2.0), (24,), ("rr", "imp")):
    if tm == "imp" and rr == 2.0: continue
    t = run(K, em, rr, wait, tm)
    if len(t) < 15: print(f"K={K} {em} rr={rr} {tm}: n={len(t)}"); continue
    h = len(t) // 2; eq = np.cumsum(t); dd = (np.maximum.accumulate(eq) - eq).max()
    print(f"K={K} entry={em} rr={rr} tp={tm}: n={len(t)} win%={100*sum(x>0 for x in t)/len(t):.0f} total={sum(t):+.0f} avg={np.mean(t):+.1f} h1={sum(t[:h]):+.0f} h2={sum(t[h:]):+.0f} maxDD={dd:.0f} worst={min(t):.0f}")
