import time, requests, pandas as pd, btc_live as b
def snap(tag):
    r = requests.get("https://www.okx.com/api/v5/market/candles", params={"instId": "BTC-USDT", "bar": "5m", "limit": 3}, timeout=20).json()["data"]
    t = requests.get("https://www.okx.com/api/v5/rubik/stat/taker-volume", params={"ccy": "BTC", "instType": "SPOT", "period": "5m", "limit": 3}, timeout=20).json()["data"]
    print(tag, pd.Timestamp.now(tz="UTC").strftime("%H:%M:%S"))
    for x in r: print("  candle", pd.to_datetime(int(x[0]), unit="ms").strftime("%H:%M"), "vol", x[5], "cf", x[8])
    for x in t: print("  taker ", pd.to_datetime(int(x[0]), unit="ms").strftime("%H:%M"), "sell", x[1], "buy", x[2], "buyratio", round(float(x[2]) / (float(x[1]) + float(x[2])), 2))
now = time.time(); nxt = (int(now // 300) + 1) * 300
time.sleep(max(0, nxt + 20 - now)); snap("t+20s")
for k, w in enumerate((40, 60, 90)):
    time.sleep(w); snap(f"t+{20 + sum((40, 60, 90)[:k + 1])}s")
