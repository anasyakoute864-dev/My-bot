import requests, pandas as pd
for per in ("5m",):
    r = requests.get("https://www.okx.com/api/v5/rubik/stat/taker-volume", params={"ccy": "BTC", "instType": "SPOT", "period": per, "limit": 500}, timeout=20).json()
    d = r.get("data") or []; print(per, "code", r.get("code"), r.get("msg"), "n", len(d))
    if d:
        print("first", d[0], "last", d[-1]); print(pd.to_datetime(int(d[0][0]), unit="ms"), pd.to_datetime(int(d[-1][0]), unit="ms"))
r = requests.get("https://www.okx.com/api/v5/market/trades", params={"instId": "BTC-USDT", "limit": 5}, timeout=20).json(); print("trades", r.get("code"), (r.get("data") or [])[:2])
r = requests.get("https://www.okx.com/api/v5/market/history-trades", params={"instId": "BTC-USDT", "limit": 100, "type": 1}, timeout=20).json(); print("hist trades", r.get("code"), len(r.get("data") or []))
