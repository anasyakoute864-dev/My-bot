"""ICT CRT + Turtle Soup + CISD على ناسداك (NQ=F, 5د). تجريبي.
مجال 8:00-9:00 ET -> سحب سيولة 9:00-11:00 -> تأكيد CISD (إغلاق تحت/فوق بداية آخر سلسلة شموع فاتجاه السحب) -> دخول."""
import pandas as pd


def _dir_candle(b, side):          # شمعة فاتجاه السحب (side=-1: سحب فوق = شموع صاعدة)
    return b["close"] > b["open"] if side == -1 else b["close"] < b["open"]


def load_nq(yf, period="5d", sym="NQ=F"):
    d = yf.download(sym, interval="5m", period=period, auto_adjust=False, progress=False)
    if hasattr(d.columns, "levels"):
        d.columns = [c[0] for c in d.columns]
    d = d.dropna(subset=["Close"]).copy()
    d.index = (d.index.tz_localize("UTC") if d.index.tz is None else d.index).tz_convert("America/New_York")
    d.columns = [c.lower() for c in d.columns]
    return d


def detect(d, now, stale_min=20):
    """يرجع قائمة إشارات (واحدة فاليوم) من آخر يوم تداول"""
    now_et = now.tz_convert("America/New_York")
    d = d[d.index + pd.Timedelta(minutes=5) <= now_et]       # شموع مسدودة فقط
    if len(d) == 0:
        return []
    day = now_et.date()
    g = d[d.index.date == day]
    r = g.between_time("08:00", "08:59")
    w = g.between_time("09:00", "11:00")
    if len(r) < 8 or len(w) < 3:
        return []
    hi8, lo8 = float(r["high"].max()), float(r["low"].min())
    pre = g.between_time("00:00", "07:59")
    for side in (-1, 1):
        ext = None
        for k in range(len(w)):
            b = w.iloc[k]
            if ext is None and ((b["high"] > hi8) if side == -1 else (b["low"] < lo8)):
                ext = float(b["high"] if side == -1 else b["low"])
            if ext is None:
                continue
            ext = max(ext, float(b["high"])) if side == -1 else min(ext, float(b["low"]))
            kk = k
            while kk >= 0 and not _dir_candle(w.iloc[kk], side):
                kk -= 1
            if kk < 0:
                continue
            s = kk
            while s - 1 >= 0 and _dir_candle(w.iloc[s - 1], side):
                s -= 1
            lvl = float(w.iloc[s]["open"])
            if (side == -1 and b["close"] < lvl) or (side == 1 and b["close"] > lvl):
                entry, sl = float(b["close"]), ext
                risk = abs(entry - sl)
                if risk <= 0 or risk > 1.5 * (hi8 - lo8):
                    ext = None
                    continue
                t = w.index[k] + pd.Timedelta(minutes=5)       # وقت إغلاق شمعة التأكيد
                if (now_et - t).total_seconds() / 60 > stale_min:
                    return []                                   # فات الوقت: ما نصيفطوش إشارة قديمة
                tp1 = entry + side * risk * 1.0
                liq = float(pre["low"].min()) if side == -1 and len(pre) else (float(pre["high"].max()) if len(pre) else None)
                tp2 = liq if liq is not None and ((side == -1 and liq < tp1) or (side == 1 and liq > tp1)) else entry + side * risk * 2.0
                return [{"key": f"crt|{day}", "side": side, "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                         "risk": risk, "hi8": hi8, "lo8": lo8, "t": t.isoformat()}]
    return []
