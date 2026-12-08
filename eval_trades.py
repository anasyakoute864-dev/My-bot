"""تقييم الإشارات اللي صيفطها البوت فعلاً (من اللوغات) بشموع 5د. النقاط = دولار فالذهب بلوت 0.01. المستويات كتتحول بالمسافة من الدخول."""
import json, sys, yfinance as yf, pandas as pd, numpy as np, collections
sig = json.load(open("analysis/signals_dec8.json"))
def load(sym):
    d = yf.download(sym, interval="5m", period="59d", auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"): d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy()
    d.index = (d.index.tz_localize("UTC") if d.index.tz is None else d.index).tz_convert("America/New_York")
    d.columns = [c.lower() for c in d.columns]; return d
D = {"gold": load("GC=F"), "nq": load("NQ=F")}
print("data end gold", D["gold"].index[-1], "nq", D["nq"].index[-1])

def anchor(d, t0):
    p = d[d.index < t0]
    return float(p["close"].iloc[-1]) if len(p) else None

def sim(d, t0, side, A, E, sl, tp=None, exit_t=None, tps=None, fill=None, cancel=None):
    """يرجع (حالة, نقاط, وقت). المستويات: lv_f = lv - E + A"""
    sh = A - E
    slf = sl + sh; tpf = tp + sh if tp is not None else None
    bars = d[d.index >= t0]
    if exit_t is not None: end = exit_t
    entry = A; filled = fill is None; start = None
    if fill is not None:
        fl = fill + sh
        for ts, b in bars.iterrows():
            if exit_t is not None and ts >= exit_t: return ("no-fill", 0.0, ts)
            if ts > t0 + pd.Timedelta(hours=5): return ("no-fill", 0.0, ts)
            if cancel is not None and ((side == 1 and b.close < cancel + sh) or (side == -1 and b.close > cancel + sh)): return ("cancelled", 0.0, ts)
            if (side == 1 and b.low <= fl) or (side == -1 and b.high >= fl):
                entry = fl; filled = True; start = ts; break
        if not filled: return ("pending", 0.0, None)
        bars = bars[bars.index > start]
    last = None
    for ts, b in bars.iterrows():
        if exit_t is not None and ts >= exit_t:
            return ("time", (float(b.open) - entry) * side, ts)
        if (side == 1 and b.low <= slf) or (side == -1 and b.high >= slf): return ("SL", (slf - entry) * side, ts)
        if tpf is not None and ((side == 1 and b.high >= tpf) or (side == -1 and b.low <= tpf)): return ("TP", (tpf - entry) * side, ts)
        last = b
    if last is None: return ("open", 0.0, None)
    return ("open", (float(last.close) - entry) * side, bars.index[-1])

def et(s): return pd.Timestamp(s, tz="UTC").tz_convert("America/New_York")
rows = []
ladder = []
swx = collections.defaultdict(list)
for s in sig:
    if s["kind"] == "swing_exit": swx[s["variant"]].append(s)
for s in sig:
    k = s["kind"]
    if k == "swing_exit": continue
    inst = "nq" if k in ("crt_nq", "o45_nq") else "gold"
    d = D[inst]
    ts = et(s["send_utc"]); t0 = ts.floor("5min")
    A = anchor(d, t0)
    if A is None: continue
    side, E = s["side"], s["entry"]
    exit_t = None
    if s.get("exit_h"):
        x = t0.normalize() + pd.Timedelta(hours=s["exit_h"])
        if x <= t0: x += pd.Timedelta(days=1)
        exit_t = x
    if k == "score":
        tps = s["tps"]
        st, pts, tt = sim(d, t0, side, A, E, s["sl"], tp=tps[0])
        # أعلى هدف وصل قبل الستوب
        mx = 0
        for j, tpj in enumerate(tps):
            r = sim(d, t0, side, A, E, s["sl"], tp=tpj)
            if r[0] == "TP": mx = j + 1
        # سلم الأهداف: 5 أجزاء متساوية. قبل TP1 الستوب الأصلي؛ من بعد TP1 الستوب = الدخول
        tot = 0.0
        if st == "TP":
            for tpj in tps:
                r = sim(d, t0, side, A, E, s["sl"], tp=tpj)
                if r[0] == "TP": tot += abs(tpj - E)
                else:
                    # ما وصلش هاد الهدف: خروج فالدخول (0) إلا رجع السعر ليه من بعد TP1، وإلا فالسعر الحالي
                    tot += 0.0
            tot /= len(tps)
        elif st == "SL": tot = pts
        ladder.append(tot)
        res = (st, pts, mx)
    elif k in ("crabel", "daily"):
        res = sim(d, t0, side, A, E, s["sl"], tp=s["tp"], exit_t=exit_t)[:2] + (None,)
    elif k == "swing":
        st, pts, tt = sim(d, t0, side, A, E, s["sl"], tp=s["tp"])
        if st == "open":
            for x in swx[s["variant"]]:
                if x["send_utc"] > s["send_utc"] and x["side"] == side: st, pts = "channel", x["pts"]; break
        res = (st, pts, None)
    elif k == "smc":
        res = sim(d, t0, side, A, E, s["sl"], tp=s["tp"], fill=E, cancel=s.get("cancel"))[:2] + (None,)
    elif k == "o45_gold":
        res = sim(d, t0, side, A, E, s["sl"], exit_t=t0.normalize() + pd.Timedelta(hours=16))[:2] + (None,)
    elif k == "o45_nq":
        res = sim(d, t0, side, A, E, s["sl"], exit_t=t0.normalize() + pd.Timedelta(hours=16))[:2] + (None,)
    elif k == "crt_nq":
        res = sim(d, t0, side, A, E, s["sl"], tp=s["tp1"], exit_t=t0.normalize() + pd.Timedelta(hours=16))[:2] + (None,)
    key = k + (":" + s["variant"] if k == "swing" else "")
    rows.append((key, str(t0)[:16], "BUY" if side == 1 else "SELL", E, res[0], round(res[1], 1), res[2]))
    print(f"{key:12} {str(t0)[5:16]} {'BUY ' if side==1 else 'SELL'} @{E:.0f} -> {res[0]:9} {res[1]:+7.1f} {('maxTP='+str(res[2])) if res[2] is not None else ''}")
print("\n=== ملخص ===")
by = collections.defaultdict(list)
for r in rows: by[r[0]].append(r)
for k, v in sorted(by.items()):
    closed = [r for r in v if r[4] in ("TP", "SL", "time", "channel")]
    w = sum(1 for r in closed if r[5] > 0); l = sum(1 for r in closed if r[5] <= 0)
    op = [r for r in v if r[4] == "open"]; nf = [r for r in v if r[4] in ("no-fill", "cancelled", "pending")]
    print(f"{k:14} n={len(v)} مسدودة={len(closed)} ربح={w} خسارة={l} مفتوحة={len(op)} (عائمة {sum(r[5] for r in op):+.0f}) ماتنفذاتش={len(nf)} | نقاط مسدودة={sum(r[5] for r in closed):+.0f}")

print(f"\nسكور بسلم الأهداف (5 أجزاء، ستوب للدخول من بعد TP1): مجموع = {sum(ladder):+.0f} نقطة لكل لوت 0.01 (متوسط الصفقة {np.mean(ladder):+.1f}) مقابل TP1 فقط")

print("\n=== السكور بستوب ثابت مختلف (الهدف الأول / سلم الأهداف) ===")
for cap in (2, 3, 5, 10, 0):
    w1 = l1 = 0; p1 = 0.0; lad = 0.0
    for s in sig:
        if s["kind"] != "score": continue
        d = D["gold"]; ts = et(s["send_utc"]); t0 = ts.floor("5min"); A = anchor(d, t0)
        side, E = s["side"], s["entry"]; tps = s["tps"]
        slp = s["sl"] if cap == 0 else (E - cap if side == 1 else E + cap)
        if cap and abs(E - s["sl"]) < cap: slp = s["sl"]       # نصغرو غير ملي يكون الأصلي أكبر
        st, pts, _ = sim(d, t0, side, A, E, slp, tp=tps[0])
        if st == "TP":
            w1 += 1; p1 += pts
            t = 0.0
            for tpj in tps:
                if sim(d, t0, side, A, E, slp, tp=tpj)[0] == "TP": t += abs(tpj - E)
            lad += t / len(tps)
        else:
            l1 += 1; p1 += pts; lad += pts
    n = w1 + l1
    print(f"stop={'الأصلي' if cap==0 else cap}: ربح={w1} خسارة={l1} ({100*w1/n:.0f}%) TP1-فقط={p1:+.0f} سلم={lad:+.0f}")

print("\n=== هدف ثابت بالدولار × ستوب (على إشارات السكور، دخول فوري) ===")
for tpd in (6, 8, 12, 15):
    for cap in (3, 5, 10, 15, 0):
        w = l = o = 0; tot = 0.0; worst = 0.0
        for s in sig:
            if s["kind"] != "score": continue
            d = D["gold"]; ts = et(s["send_utc"]); t0 = ts.floor("5min"); A = anchor(d, t0)
            side, E = s["side"], s["entry"]
            slp = s["sl"] if cap == 0 or abs(E - s["sl"]) < cap else (E - cap if side == 1 else E + cap)
            st, pts, _ = sim(d, t0, side, A, E, slp, tp=E + side * tpd)
            if st == "TP": w += 1; tot += pts
            elif st == "SL": l += 1; tot += pts; worst = min(worst, pts)
            else: o += 1; tot += pts
        n = w + l + o
        print(f"TP={tpd}$ ({tpd*10}بيب) stop={'الأصلي' if cap==0 else str(cap)+'$'}: ربح={w} خسارة={l} مفتوحة={o} ({100*w/n:.0f}%) مجموع={tot:+.0f}$ لوت0.01 = {tot*13:+.0f}$ لوت0.13 | أسوأ={worst:.0f}")
