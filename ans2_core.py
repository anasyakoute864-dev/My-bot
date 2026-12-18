"""ANS v2: سحب سيولة -> MSS (تغير هيكل بشمعة قوية) + FVG -> رجوع السعر للـFVG وارتداد قوي -> إشارة. ستوب وراء السحب، هدف آخر قمة/قاع (range)."""
import numpy as np, pandas as pd
K = 3

def nearest(piv, i, px, side, lookback):
    """أقرب قمة فوق السعر (شراء) ولا أقرب قاع تحتو (بيع) من البيفوتات المؤكدة فآخر lookback شمعة"""
    c_ = [p for (j, p) in piv if i - j <= lookback and ((side == 1 and p > px) or (side == -1 and p < px))]
    if not c_: return None
    return min(c_) if side == 1 else max(c_)


def find(d, lookback=60, tp_mode="near", min_rr=1.2, react_body=0.5, disp=0.8, sweep_ttl=30, retr_ttl=24, body_min=0.5):
    """كيرجع قايمة ديال الإشارات (الدخول عند إغلاق شمعة الارتداد). كل إشارة: i (بار الإشارة), side, entry, sl, tp"""
    h, l, c, o = (d[x].values for x in ("high", "low", "close", "open")); n = len(d)
    pc = np.r_[c[0], c[:-1]]; atr = pd.Series(np.maximum.reduce([h - l, abs(h - pc), abs(l - pc)])).rolling(14).mean().values
    shs, sls = [], []                      # (index, price)
    out = []; st = {1: None, -1: None}    # حالة لكل جهة
    for i in range(30, n):
        j = i - K
        if h[j] == h[j - K:j + K + 1].max(): shs.append((j, h[j]))
        if l[j] == l[j - K:j + K + 1].min(): sls.append((j, l[j]))
        if np.isnan(atr[i]) or not shs or not sls: continue
        rng = h[i] - l[i]
        for side in (1, -1):
            s = st[side]
            # 1) سحب السيولة: شراء = لمس تحت آخر قاع وإغلاق فوقو
            if s is None or s["stage"] == 0:
                if side == 1 and l[i] < sls[-1][1] and c[i] > sls[-1][1] and sls[-1][0] < i - 1:
                    lvl = max(x[1] for x in shs[-3:]) if shs else h[i]
                    st[side] = {"stage": 1, "i0": i, "ext": l[i], "lvl": shs[-1][1], "rng_hi": h[max(0, i - lookback):i].max()}
                elif side == -1 and h[i] > shs[-1][1] and c[i] < shs[-1][1] and shs[-1][0] < i - 1:
                    st[side] = {"stage": 1, "i0": i, "ext": h[i], "lvl": sls[-1][1], "rng_lo": l[max(0, i - lookback):i].min()}
                continue
            if i - s["i0"] > sweep_ttl: st[side] = None; continue
            # تحديث أقصى السحب
            if side == 1: s["ext"] = min(s["ext"], l[i])
            else: s["ext"] = max(s["ext"], h[i])
            if s["stage"] == 1:                                   # 2) MSS + FVG
                if rng <= 0 or abs(c[i] - o[i]) / rng < body_min or rng < disp * atr[i]: continue
                if side == 1 and c[i] > o[i] and c[i] > s["lvl"] and l[i] > h[i - 2]:
                    s.update(stage=2, i1=i, zlo=h[i - 2], zhi=l[i])
                elif side == -1 and c[i] < o[i] and c[i] < s["lvl"] and h[i] < l[i - 2]:
                    s.update(stage=2, i1=i, zlo=h[i], zhi=l[i - 2])
            elif s["stage"] == 2:                                 # 3) رجوع للـFVG + ارتداد قوي
                if i - s["i1"] > retr_ttl: st[side] = None; continue
                if (side == 1 and l[i] < s["ext"]) or (side == -1 and h[i] > s["ext"]): st[side] = None; continue
                mid = (s["zlo"] + s["zhi"]) / 2
                if i == s["i1"]: continue
                if side == 1 and l[i] <= s["zhi"] and c[i] > o[i] and c[i] > mid and rng > 0 and (c[i] - o[i]) / rng >= react_body:
                    sl_ = s["ext"] - 0.1 * atr[i]; tp = nearest(shs, i, c[i], 1, lookback) if tp_mode == "near" else s["rng_hi"]; risk = c[i] - sl_
                    if risk > 0 and tp is not None and tp > c[i] and (tp - c[i]) / risk >= min_rr and risk <= 4 * atr[i]:
                        out.append({"i": i, "side": 1, "entry": c[i], "sl": sl_, "tp": tp, "risk": risk, "zone": (s["zlo"], s["zhi"]), "sweep": s["ext"]})
                    st[side] = None
                elif side == -1 and h[i] >= s["zlo"] and c[i] < o[i] and c[i] < mid and rng > 0 and (o[i] - c[i]) / rng >= react_body:
                    sl_ = s["ext"] + 0.1 * atr[i]; tp = nearest(sls, i, c[i], -1, lookback) if tp_mode == "near" else s["rng_lo"]; risk = sl_ - c[i]
                    if risk > 0 and tp is not None and tp < c[i] and (c[i] - tp) / risk >= min_rr and risk <= 4 * atr[i]:
                        out.append({"i": i, "side": -1, "entry": c[i], "sl": sl_, "tp": tp, "risk": risk, "zone": (s["zlo"], s["zhi"]), "sweep": s["ext"]})
                    st[side] = None
    return out

def simulate(d, sigs, cost, maxbars=300):
    h, l, c = d.high.values, d.low.values, d.close.values; n = len(d); res = []; busy = 0
    for x in sigs:
        i = x["i"]
        if i < busy: continue
        s = x["side"]; m = i + 1; r = None
        while m < min(n, i + maxbars):
            if (s == 1 and l[m] <= x["sl"]) or (s == -1 and h[m] >= x["sl"]): r = -x["risk"]; break
            if (s == 1 and h[m] >= x["tp"]) or (s == -1 and l[m] <= x["tp"]): r = abs(x["tp"] - x["entry"]); break
            m += 1
        if r is None: r = (c[min(m, n - 1)] - x["entry"]) * s
        res.append(r - cost(x["entry"])); busy = m + 1
    return res
