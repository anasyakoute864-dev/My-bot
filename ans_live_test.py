import pandas as pd, ans_live as a
now = pd.Timestamp.now(tz="UTC")
for inst in ("XAUT-USDT", "BTC-USDT"):
    df = a.load(inst); print(inst, "candles", len(df), df.index[0], "→", df.index[-1], "last", df.close.iloc[-1])
    xs = a.signals(df, now, window_min=60 * 24)
    print(inst, "signals in last 24h:", len(xs))
    for x in xs:
        st, t = a.evaluate(df, x); print("  ", x["t"][11:16], "UTC", "BUY" if x["side"] == 1 else "SELL", round(x["entry"], 2), "sl", round(x["sl"], 2), "tp", round(x["tp"], 2), "->", st)
    print(inst, "last-50min signals:", len(a.signals(df, now, 50)))
