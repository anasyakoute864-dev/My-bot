"""إعادة حساب BTC التشبع من الشموع الحقيقية بنفس كود البوت: صفقة وحدة لكل فريم + راحة 3 شموع."""
import requests, pandas as pd, btc_rsi_live as b, btc_live
def hist(tf, days=8):
    rows, after = [], None
    while True:
        p = {"instId": "BTC-USDT", "bar": tf, "limit": 100}
        if after: p["after"] = after
        r = requests.get("https://www.okx.com/api/v5/market/history-candles", params=p, timeout=20).json().get("data") or []
        if not r: break
        rows += r; after = r[-1][0]
        if pd.Timestamp(int(after), unit="ms", tz="UTC") < pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days): break
    d = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "v", "vc", "vq", "cf"]).drop_duplicates("ts")
    d = d[d.cf == "1"][["ts", "open", "high", "low", "close"]].astype(float)
    d.index = pd.to_datetime(d.ts, unit="ms", utc=True); return d.drop(columns="ts").sort_index()
start = pd.Timestamp("2026-12-19 01:00", tz="UTC"); now = pd.Timestamp.now(tz="UTC"); tot = 0; allr = []
import os
for tf in ("15m",):
    df = hist(tf); print(tf, "candles", len(df), df.index[0], "->", df.index[-1])
    import os
    K=os.getenv("TK"); K=float(K) if K else None
    print("TK",K); sg = [x for x in b.signals(df, tf, now, window_min=10**6, trend_k=K) if pd.Timestamp(x["t"]) >= start]
    busy_until = pd.Timestamp("2000-01-01", tz="UTC")
    for x in sg:
        tx = pd.Timestamp(x["t"])
        if tx <= busy_until: continue
        kind, pts, rt = btc_live.evaluate(df, x)
        allr.append((tx, tf, x["side"], round(x["entry"]), kind, round(pts)))
        busy_until = (pd.Timestamp(rt) if rt is not None else now) + pd.Timedelta(minutes=3 * b.MIN[tf])
for r in sorted(allr): print("TRADE", r[0].strftime("%d/%m %H:%M UTC"), r[1], "شراء" if r[2] == 1 else "بيع", r[3], r[4], r[5])
w = [r for r in allr if r[4] == "tp"]; l = [r for r in allr if r[4] == "sl"]; o = [r for r in allr if r[4] is None]
print(f"wins {len(w)} {sum(r[5] for r in w):+d} | losses {len(l)} {sum(r[5] for r in l):+d} | open {len(o)} | net {sum(r[5] for r in w + l):+d}")

d=df; p=b.prep(d.copy()); print("last 15m RSI min/max (3d):", round(p.rsi.iloc[-288:].min(),1), round(p.rsi.iloc[-288:].max(),1), "dist last:", round(p.dist.iloc[-1],2), "dist range 3d:", round(p.dist.iloc[-288:].min(),1), round(p.dist.iloc[-288:].max(),1))
