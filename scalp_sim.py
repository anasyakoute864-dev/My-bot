"""محاكاة ScalpPowerEA على الذهب 1د (yfinance GC=F آخر 7 أيام) بتجربة عدة ستوبات/أهداف.
مسار السعر داخل الشمعة تقريبي: O -> (L ثم H إلا صاعدة، H ثم L إلا نازلة) -> C بخطوات 0.1$. السبريد 0.32$. النتيجة لكل 0.01 لوت."""
import itertools, sys, numpy as np, pandas as pd, yfinance as yf
import os
SPREAD = float(os.getenv("SPREAD", "0.32")); SC = float(os.getenv("SCALE", "1")); STEP_PX = 0.10 * SC; MAXOPEN = 10; SYM = os.getenv("SYM", "GC=F")

def load():
    df = yf.download(SYM, period="7d", interval="1m", progress=False, auto_adjust=False)
    if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
    return df[["Open", "High", "Low", "Close"]].dropna()

def path(o, h, l, c):
    pts = [o, l, h, c] if c >= o else [o, h, l, c]
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(abs(b - a) / STEP_PX))
        out.extend(np.linspace(a, b, n, endpoint=False))
    out.append(pts[-1]); return out

def build(df):
    ticks = []  # (price, bar_open, bar_idx)
    for i, (o, h, l, c) in enumerate(df.values):
        for p in path(o, h, l, c): ticks.append((p, o, i))
    return ticks

def sim(ticks, sl, tp, step, first, trail_start=0, trail=0):
    pos = []; pnl = []; lastbar = -1
    for p, bo, bi in ticks:
        bid = p; ask = p + SPREAD
        # ستوب متحرك + إغلاقات
        keep = []
        for d, e, s, t in pos:
            if d > 0:
                if trail_start and bid - e >= trail_start: s = max(s, bid - trail)
                if bid <= s: pnl.append(s - e); continue
                if t and bid >= t: pnl.append(t - e); continue
            else:
                if trail_start and e - ask >= trail_start: s = min(s, ask + trail)
                if ask >= s: pnl.append(e - s); continue
                if t and ask <= t: pnl.append(e - t); continue
            keep.append((d, e, s, t))
        pos = keep
        n = len(pos)
        if n >= MAXOPEN: continue
        if n == 0:
            if bid - bo >= first: pos.append((1, ask, ask - sl, ask + tp if tp else 0))
            elif bo - bid >= first: pos.append((-1, bid, bid + sl, bid - tp if tp else 0))
        else:
            d = pos[0][0]
            ext = max(x[1] for x in pos) if d > 0 else min(x[1] for x in pos)
            if d > 0 and ask >= ext + step: pos.append((1, ask, ask - sl, ask + tp if tp else 0))
            if d < 0 and bid <= ext - step: pos.append((-1, bid, bid + sl, bid - tp if tp else 0))
    return np.array(pnl)

def stats(a):
    if len(a) == 0: return (0, 0.0, 0.0)
    return (len(a), 100 * (a > 0).mean(), a.sum())

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "both":
    pass
elif __name__ == "__main__":
    df = load(); print("bars", len(df), df.index[0], df.index[-1])
    ticks = build(df); print("ticks", len(ticks))
    half = len(ticks) // 2
    rows = []
    for sl, tp, step, first in itertools.product([x*SC for x in [0.6, 1.0, 1.5, 2.5, 4.0]], [x*SC for x in [0.5, 1.0, 1.5, 2.5]], [x*SC for x in [0.25, 0.5, 1.0]], [x*SC for x in [0.2, 0.5]]):
        a = sim(ticks, sl, tp, step, first)
        n, w, net = stats(a)
        n1, w1, net1 = stats(sim(ticks[:half], sl, tp, step, first)); n2, w2, net2 = stats(sim(ticks[half:], sl, tp, step, first))
        rows.append((net, sl, tp, step, first, n, w, net1, net2))
    rows.sort(reverse=True)
    print("net/0.01lot | SL TP step first | trades win% | half1 half2")
    for r in rows[:12]: print(f"{r[0]:8.1f} | SL{r[1]} TP{r[2]} st{r[3]} f{r[4]} | {r[5]} {r[6]:.0f}% | {r[7]:.1f} {r[8]:.1f}")
    print("... worst:")
    for r in rows[-3:]: print(f"{r[0]:8.1f} | SL{r[1]} TP{r[2]} st{r[3]} f{r[4]} | {r[5]} {r[6]:.0f}% | {r[7]:.1f} {r[8]:.1f}")
    cur = [r for r in rows if (r[1], r[2], r[3], r[4]) == (0.6, 0.5, 0.25, 0.2)]
    print("الإعداد الحالي SL0.6 TP0.5 step0.25 first0.2 (خاصو 0.25): ", [(round(r[0], 1), r[5], round(r[6])) for r in rows if r[1] == 0.6 and r[2] == 0.5 and r[3] == 0.25 and r[4] == 0.2])
    pos = sum(1 for r in rows if r[0] > 0 and r[7] > 0 and r[8] > 0)
    print(f"تركيبات رابحة فالنصفين: {pos} من {len(rows)}")


def sim_both(ticks, sl, tp, a):
    """شراء وبيع معلقين: كل جهة صفقة وحدة. الدخول ملي السعر يعدّي المرجع بـ a، السد على ربح tp أو خسارة sl."""
    pnl = []; buy = None; sell = None; rb = ticks[0][0]; rs = ticks[0][0]
    for p, bo, bi in ticks:
        bid = p; ask = p + SPREAD
        if buy:
            if bid >= buy[1] + tp: pnl.append(tp); buy = None; rb = bid
            elif bid <= buy[1] - sl: pnl.append(-sl); buy = None; rb = bid
        if sell:
            if ask <= sell[1] - tp: pnl.append(tp); sell = None; rs = bid
            elif ask >= sell[1] + sl: pnl.append(-sl); sell = None; rs = bid
        if not buy:
            if ask >= rb + a: buy = (1, ask)
            elif bid < rb - 3: rb = bid + 0  # تتبع المرجع نازل
        if not sell:
            if bid <= rs - a: sell = (-1, bid)
            elif bid > rs + 3: rs = bid
    return np.array(pnl)


def run_both():
    df = load(); ticks = build(df); half = len(ticks) // 2
    rows = []
    for sl, tp, a in itertools.product([1.0, 2.0, 3.0, 5.0], [0.1, 0.2, 0.4, 0.6], [0.1, 0.3]):
        n, w, net = stats(sim_both(ticks, sl, tp, a))
        _, _, n1 = stats(sim_both(ticks[:half], sl, tp, a)); _, _, n2 = stats(sim_both(ticks[half:], sl, tp, a))
        rows.append((net, sl, tp, a, n, w, n1, n2))
    rows.sort(reverse=True)
    print("== شراء+بيع معلقين، سد على ربح صغير ==")
    for r in rows[:8]: print(f"{r[0]:8.1f} | SL{r[1]} TP{r[2]} a{r[3]} | {r[4]} صفقة {r[5]:.0f}% | {r[6]:.1f} {r[7]:.1f}")
    print("الأسوأ:", [(round(r[0]), r[1], r[2]) for r in rows[-3:]])
    print("رابحة فالنصفين:", sum(1 for r in rows if r[0] > 0 and r[6] > 0 and r[7] > 0), "من", len(rows))


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "both":
    run_both()
