"""ناسداك NQ: 9:45 نيويورك (15د من فتح 9:30): السعر فوق الافتتاح = شراء، تحت = بيع. الخروج 16:00. تجريبي."""
import pandas as pd

STOP_PCT = 0.01   # ستوب حماية (1% من الدخول)


def detect(d, now, stale_min=20, stop_pts=None):
    t = now.tz_convert("America/New_York")
    if t.weekday() >= 5:
        return []
    mins = (t - t.normalize().replace(hour=9, minute=45)).total_seconds() / 60
    if not (0 <= mins <= stale_min):
        return []
    d = d[d.index + pd.Timedelta(minutes=5) <= t]
    g = d[d.index.date == t.date()].between_time("09:30", "09:44")
    if len(g) < 3:
        return []
    o, e = float(g.iloc[0]["open"]), float(g.iloc[-1]["close"])
    side = 1 if e > o else -1 if e < o else 0
    if not side:
        return []
    return [{"key": f"o45|{t.date()}", "side": side, "entry": e, "open": o, "sl": (e - side * stop_pts) if stop_pts else e * (1 - side * STOP_PCT), "t": t.isoformat()}]
