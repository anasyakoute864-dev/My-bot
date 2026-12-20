"""نتايج 9:45 (ذهب/ناسداك) وSMC من 11 حتى 18 دجنبر. الذهب بشموع OKX XAUT (سبوت)، ناسداك NQ=F."""
import requests, pandas as pd, numpy as np, yfinance as yf
def okx(inst, days=10):
    rows, after = [], None
    while True:
        p = {"instId": inst, "bar": "5m", "limit": 100}
        if after: p["after"] = after
        r = requests.get("https://www.okx.com/api/v5/market/history-candles", params=p, timeout=20).json().get("data") or []
        if not r: break
        rows += r; after = r[-1][0]
        if pd.Timestamp(int(after), unit="ms", tz="UTC") < pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days): break
    d = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "v", "vc", "vq", "cf"]).drop_duplicates("ts")[["ts", "open", "high", "low", "close"]].astype(float)
    d.index = pd.to_datetime(d.ts, unit="ms", utc=True).dt.tz_convert("America/New_York"); return d.drop(columns="ts").sort_index()
G = okx("XAUT-USDT"); print("XAUT", G.index[0], G.index[-1])
N = yf.download("NQ=F", interval="5m", period="59d", auto_adjust=False, progress=False)
if hasattr(N.columns, "levels"): N.columns = [c[0] for c in N.columns]
N = N.dropna(subset=["Close"]).copy(); N.index = (N.index.tz_localize("UTC") if N.index.tz is None else N.index).tz_convert("America/New_York"); N.columns = [c.lower() for c in N.columns]
def day_trade(d, date, side, E, sl, shift_anchor=False):
    t0 = pd.Timestamp(f"{date} 09:45", tz="America/New_York"); x = pd.Timestamp(f"{date} 16:00", tz="America/New_York")
    sh = 0.0
    if shift_anchor:
        p = d[d.index < t0]; sh = float(p.close.iloc[-1]) - E
    slf = sl + sh; ent = E + sh
    for ts, b in d[(d.index >= t0) & (d.index < x)].iterrows():
        if (side == 1 and b.low <= slf) or (side == -1 and b.high >= slf): return "ستوب", (slf - ent) * side
    q = d[d.index >= x]
    if not len(q): return "مفتوحة", 0.0
    return "إغلاق 16:00", (float(q.open.iloc[0]) - ent) * side
gold = [("2026-12-11", -1, 3687, 3727), ("2026-12-14", 1, 3683, 3643), ("2026-12-15", -1, 3694, 3734), ("2026-12-16", -1, 3647, 3687), ("2026-12-17", 1, 3669, 3629), ("2026-12-18", -1, 3633, 3673)]
nq = [("2026-12-11", -1, 26024, 26284), ("2026-12-14", 1, 26649, 26382), ("2026-12-15", 1, 26482, 26217), ("2026-12-16", -1, 26306, 26569), ("2026-12-17", 1, 27176, 26904), ("2026-12-18", 1, 27706, 27428)]
print("== الذهب 9:45 (بلوت 0.01: 1$ = 1$) =="); tg = 0
for dte, s, E, sl in gold:
    st, p = day_trade(G, dte, s, E, sl); tg += p; print(dte, "شراء" if s == 1 else "بيع", E, st, f"{p:+.1f}")
print(f"المجموع الذهب 9:45: {tg:+.1f}$")
print("== ناسداك 9:45 (نقاط NQ، ستوب 1%) =="); tn = 0
for dte, s, E, sl in nq:
    st, p = day_trade(N, dte, s, E, sl, True); tn += p; print(dte, "شراء" if s == 1 else "بيع", E, st, f"{p:+.0f}")
print(f"المجموع ناسداك 9:45: {tn:+.0f} نقطة NQ")
smc = [("2026-12-15 15:45", -1, 3714, 3730, 3694, 3716), ("2026-12-16 02:00", -1, 3692, 3700, 3675, 3693), ("2026-12-16 14:00", 1, 3627, 3613, 3649, 3619),
       ("2026-12-17 03:15", -1, 3683, 3690, 3654, 3685), ("2026-12-17 16:15", -1, 3703, 3714, 3657, 3706), ("2026-12-18 07:45", 1, 3657, 3648, 3679, 3655)]
print("== SMC (أوامر Limit، بلوت 0.01) =="); ts_ = 0
for tstr, s, ent, sl, tp, cancel in smc:
    t0 = pd.Timestamp(tstr, tz="America/New_York") + pd.Timedelta(minutes=15); fill = None; res = ("ما تنفذش/تلغى", 0.0)
    for ts, b in G[G.index >= t0].iterrows():
        if fill is None and ts > t0 + pd.Timedelta(hours=5): break
        if fill is None:
            if (s == 1 and b.close < cancel) or (s == -1 and b.close > cancel): res = ("تلغى", 0.0); break
            if (s == 1 and b.low <= ent) or (s == -1 and b.high >= ent): fill = ts; res = ("تنفذ ومفتوح", 0.0)
            else: continue
            if (s == 1 and b.low <= sl) or (s == -1 and b.high >= sl): res = ("ستوب", -abs(ent - sl)); break
            continue
        if (s == 1 and b.low <= sl) or (s == -1 and b.high >= sl): res = ("ستوب", -abs(ent - sl)); break
        if (s == 1 and b.high >= tp) or (s == -1 and b.low <= tp): res = ("هدف", abs(tp - ent)); break
    if res[0] == "تنفذ ومفتوح": last = G.close.iloc[-1]; res = ("مفتوحة", (last - ent) * s)
    ts_ += res[1]; print(tstr, "شراء" if s == 1 else "بيع", ent, res[0], f"{res[1]:+.1f}")
print(f"المجموع SMC: {ts_:+.1f}$")
