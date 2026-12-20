"""ANS: BOS + FVG (imbalance) + Order Block، فريم 5د، أمر Limit فـ50% ديال FVG، ستوب وراء OB، هدف RR. شموع OKX (XAUT-USDT = ذهب، BTC-USDT)."""
import os, numpy as np, pandas as pd, requests

K = 3; BODY_MIN = 0.6; DISP = float(os.getenv("ANS_DISP", "1.2")); RR = float(os.getenv("ANS_RR", "2.0"))
OB_BACK = 6; VALID = 24; MAXRISK = 3.0; BAR_MIN = 5


def load(inst, n=300):
    r = requests.get("https://www.okx.com/api/v5/market/candles", params={"instId": inst, "bar": "5m", "limit": n}, timeout=20).json()
    df = pd.DataFrame(r.get("data") or [], columns=["ts", "open", "high", "low", "close", "volume", "vc", "vq", "cf"])
    df = df[df.cf == "1"][["ts", "open", "high", "low", "close"]].astype(float)
    df.index = pd.to_datetime(df.ts, unit="ms", utc=True)
    return df.drop(columns="ts").sort_index()


def _prep(df):
    d = df.copy(); pc = d.close.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).rolling(14).mean()
    return d


def signals(df, now, window_min=50):
    d = _prep(df); h, l, c, o, atr = (d[x].values for x in ("high", "low", "close", "open", "atr")); n = len(d)
    shs, sls = [], []; out = []
    for i in range(30, n):
        j = i - K
        if h[j] == h[j - K:j + K + 1].max(): shs.append(h[j])
        if l[j] == l[j - K:j + K + 1].min(): sls.append(l[j])
        if (now - d.index[i]).total_seconds() / 60 - BAR_MIN > window_min or not shs or not sls or np.isnan(atr[i]): continue
        rng = h[i] - l[i]
        if rng <= 0 or abs(c[i] - o[i]) / rng < BODY_MIN or rng < DISP * atr[i]: continue
        side = 0
        if c[i] > o[i] and c[i] > shs[-1] and c[i - 1] <= shs[-1] and l[i] > h[i - 2]: side = 1
        if c[i] < o[i] and c[i] < sls[-1] and c[i - 1] >= sls[-1] and h[i] < l[i - 2]: side = -1
        if not side: continue
        ob = next((b for b in range(i - 1, max(i - OB_BACK, 1), -1) if (side == 1 and c[b] < o[b]) or (side == -1 and c[b] > o[b])), None)
        if ob is None: continue
        gap = (h[i - 2], l[i]) if side == 1 else (h[i], l[i - 2])
        entry = (gap[0] + gap[1]) / 2
        stop = (l[ob] - 0.1 * atr[i]) if side == 1 else (h[ob] + 0.1 * atr[i])
        risk = abs(entry - stop)
        if risk <= 0 or risk > MAXRISK * atr[i] or (side == 1 and stop >= entry) or (side == -1 and stop <= entry): continue
        t = d.index[i]
        out.append({"key": f"ans{int(t.timestamp())}", "t": str(t), "side": side, "entry": float(entry), "sl": float(stop),
                    "tp": float(entry + side * RR * risk), "risk": float(risk), "gap": (float(gap[0]), float(gap[1])), "ob": (float(l[ob]), float(h[ob]))})
    return out


def evaluate(df, pos):
    """('pending'|'cancel'|'open'|'tp'|'sl', وقت). الستوب أولاً فنفس الشمعة، وشمعة التنفيذ ما كنحسبوش فيها الهدف"""
    d = df[df.index > pd.Timestamp(pos["t"])]; s = pos["side"]; filled = None
    for k, (t, r) in enumerate(d.iterrows()):
        if filled is None:
            # السعر خاصو يمر بالدخول قبل الستوب. إلا لمس الاثنين فنفس الشمعة = تنفذ وضرب الستوب (خسارة)، ماشي إلغاء
            if (s == 1 and r.low <= pos["entry"]) or (s == -1 and r.high >= pos["entry"]): filled = t
            elif k + 1 >= VALID: return "cancel", t
            if filled is not None:
                if (s == 1 and r.low <= pos["sl"]) or (s == -1 and r.high >= pos["sl"]): return "sl", t
            continue
        if (s == 1 and r.low <= pos["sl"]) or (s == -1 and r.high >= pos["sl"]): return "sl", t
        if (s == 1 and r.high >= pos["tp"]) or (s == -1 and r.low <= pos["tp"]): return "tp", t
    return ("open", filled) if filled is not None else ("pending", None)


# ===== ANS 2: سحب سيولة + MSS + FVG + ارتداد، هدف أقرب قمة/قاع =====
def signals2(df, now, window_min=50):
    import ans2_core
    d = df.reset_index(drop=True); out = []
    for x in ans2_core.find(d, lookback=40, tp_mode="near", min_rr=0.5, react_body=0.4):
        t = df.index[x["i"]]
        if (now - t).total_seconds() / 60 - BAR_MIN > window_min: continue
        out.append({"key": f"ans2{int(t.timestamp())}", "t": str(t), "side": x["side"], "entry": float(x["entry"]), "sl": float(x["sl"]),
                    "tp": float(x["tp"]), "risk": float(x["risk"]), "zone": (float(x["zone"][0]), float(x["zone"][1])), "sweep": float(x["sweep"])})
    return out


def evaluate2(df, pos):
    """دخول فوري (سوق) عند إغلاق الشمعة. ('open'|'tp'|'sl', وقت). الستوب أولاً فنفس الشمعة"""
    for t, r in df[df.index > pd.Timestamp(pos["t"])].iterrows():
        if (pos["side"] == 1 and r.low <= pos["sl"]) or (pos["side"] == -1 and r.high >= pos["sl"]): return "sl", t
        if (pos["side"] == 1 and r.high >= pos["tp"]) or (pos["side"] == -1 and r.low <= pos["tp"]): return "tp", t
    return "open", None
