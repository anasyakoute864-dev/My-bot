"""سكور: كل إشارة شحال هدف درب (من 5) ونتيجة السلم (5 أجزاء، ستوب للدخول من بعد TP1) مقابل TP1 فقط، بلوت 0.5 (1$ حركة = 50$)."""
import json, yfinance as yf, pandas as pd, numpy as np
LOT = float(__import__("os").environ.get("LOT", "0.5")); MULT = LOT * 100     # 0.01 لوت = 1$ لكل 1$
sig = json.load(open("analysis/score_live.json"))
d = yf.download("GC=F", interval="5m", period="59d", auto_adjust=False, progress=False)
if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
d = d.dropna(subset=["Close"]).copy()
d.index = (d.index.tz_localize("UTC") if d.index.tz is None else d.index).tz_convert("America/New_York"); d.columns = [c.lower() for c in d.columns]
print("data end", d.index[-1])
def sim(t0, side, A, E, sl, tp):
    sh = A - E; slf = sl + sh; tpf = tp + sh; last = None
    for ts, b in d[d.index >= t0].iterrows():
        if (side == 1 and b.low <= slf) or (side == -1 and b.high >= slf): return "SL", (slf - A) * side
        if (side == 1 and b.high >= tpf) or (side == -1 and b.low <= tpf): return "TP", (tpf - A) * side
        last = b
    return "open", ((float(last.close) - A) * side if last is not None else 0.0)
rows = []; tot_l = tot_1 = 0
for s in sig:
    t0 = pd.Timestamp(s["t_et"]); p = d[d.index < t0]
    if not len(p) or t0 > d.index[-1]: continue
    A = float(p.close.iloc[-1]); side, E, sl, tps = s["side"], s["entry"], s["sl"], s["tps"]
    st1, pts1 = sim(t0, side, A, E, sl, tps[0])
    hits = sum(1 for tp in tps if sim(t0, side, A, E, sl, tp)[0] == "TP")
    if st1 == "TP": lad = sum(abs(tp - E) for tp in tps[:hits]) / 5; one = abs(tps[0] - E)
    elif st1 == "SL": lad = one = -abs(sl - E)
    else: lad = one = pts1
    tot_l += lad; tot_1 += one
    rows.append((t0.strftime("%d/%m %H:%M"), "شراء" if side == 1 else "بيع", st1, hits, round(one, 1), round(lad, 1)))
print("الوقت(نيويورك) | الاتجاه | حالة TP1 | أهداف ضربت | TP1 فقط ($/0.01) | السلم ($/0.01)")
for r in rows: print(" | ".join(str(x) for x in r))
n = len(rows); w = sum(1 for r in rows if r[2] == "TP"); l = sum(1 for r in rows if r[2] == "SL"); o = n - w - l
dist = {k: sum(1 for r in rows if r[2] == "TP" and r[3] == k) for k in range(1, 6)}
print(f"عدد {n} | TP1 ضرب {w} | ستوب {l} | مفتوحة {o}"); print("توزيع الأهداف الضاربة (1..5):", dist)
print(f"TP1 فقط: {tot_1:+.1f} $ بلوت 0.01  => {tot_1*MULT/1:+.0f}$ بلوت {LOT}")
print(f"السلم 5 أجزاء: {tot_l:+.1f} $ بلوت 0.01 => {tot_l*MULT/1:+.0f}$ بلوت {LOT}")

COST = 0.57
w1 = [r for r in rows if r[2] == "TP"]; l1 = [r for r in rows if r[2] == "SL"]
print(f"--- بعد سبريد {COST}$ لكل صفقة (بلوت 0.01): TP1 فقط {tot_1 - COST*n:+.1f}$ | السلم {tot_l - COST*n:+.1f}$")
for nm, sd in (("شراء", "شراء"), ("بيع", "بيع")):
    rr = [r for r in rows if r[1] == sd]
    if rr: print(f"{nm}: n={len(rr)} TP1={sum(1 for r in rr if r[2]=='TP')} SL={sum(1 for r in rr if r[2]=='SL')} TP1فقط={sum(r[4] for r in rr):+.1f} سلم={sum(r[5] for r in rr):+.1f}")
import collections
wk = collections.defaultdict(lambda: [0, 0.0])
for r in rows:
    k = r[0][3:5] + "-" + r[0][:2]; wk[r[0][3:5]+"/"+str(int(r[0][:2])//8)][0] += 1; wk[r[0][3:5]+"/"+str(int(r[0][:2])//8)][1] += r[4]
print("حسب فترات 8 أيام (شهر/فترة): عدد، TP1فقط$:", {k: (v[0], round(v[1], 1)) for k, v in sorted(wk.items())})
print("شبه تعادل: نسبة TP1 =", f"{len(w1)/max(1,len(w1)+len(l1))*100:.0f}%")
