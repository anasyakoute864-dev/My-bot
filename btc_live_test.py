import os, requests, pandas as pd, btc_live as b
df = b.load(300); print("candles", len(df), df.index[0], df.index[-1], "last close", df.close.iloc[-1])
d = b.prep(df); found = []
for mode in "ABC":
    b.MODE = mode; n = 0
    for i in range(60, len(d)):
        if b.side_of(d, i): n += 1; found.append((mode, d.index[i], b.side_of(d, i), float(d.close.iloc[i]), float(d.rvol.iloc[i])))
    print("mode", mode, "signals in last 300 candles:", n)
b.MODE = "A"; x = b.detect(df, pd.Timestamp.now(tz="UTC")); print("live detect now:", x)
last = [f for f in found if f[0] == "A"][-1:] 
txt = f"🧪 اختبار BTC فوليم (الإرسال خدام ✅)\nآخر شمعة 5د مسدودة: {df.index[-1].tz_convert('America/New_York').strftime('%H:%M')} نيويورك، سعر BTC {df.close.iloc[-1]:.0f}\nفوليم نسبي دابا: {d.rvol.iloc[-1]:.1f}× (الشرط ≥ {b.RVOL})\nإشارة حيّة دابا: {'نعم' if x else 'لا، ما كاينش شرط محقق دابا'}\n"
if last:
    m, t, s, p, rv = last[0]; txt += f"آخر إشارة نمط A فالـ25 ساعة لي فاتت: {'شراء' if s == 1 else 'بيع'} @ {p:.0f} ({t.tz_convert('America/New_York').strftime('%H:%M')} نيويورك، فوليم {rv:.1f}×)\n"
txt += "من هنا غادي توصلك الإشارات الحقيقية أوتوماتيك."
r = requests.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage", data={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": txt}, timeout=20)
print("telegram:", r.status_code)
