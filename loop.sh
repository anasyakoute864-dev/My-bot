#!/usr/bin/env bash
# يشغل البوت كل 5 دقايق على حدود الخمس دقايق: كل ربع ساعة تحليل كامل (ذهب + كولشي)، وبين هادو دورة خفيفة (BTC + ANS + ردود تلغرام).
# من بعد LOOP_MINUTES كيسالي باش يتحفظ الـ state. الـ workflow كيعاود يشغلو بوحدو (تشغيل سلسلة).
BOT_CMD="${BOT_CMD:-python gold_bot.py}"
STEP="${STEP_SECONDS:-300}"
END=$(( $(date +%s) + ${LOOP_MINUTES:-50} * 60 ))
KIND=full
while :; do
  if [ "$KIND" = full ]; then
    $BOT_CMD 2>&1 | tee -a bot_run.log || true
  else
    CRYPTO_ONLY=1 $BOT_CMD 2>&1 | tee -a bot_run.log || true
  fi
  now=$(date +%s)
  next=$(( (now / STEP + 1) * STEP + 20 ))     # الخمس دقايق الجاية + 20 ثانية (باش الشمعة تتسد وتوصل داتا)
  [ "$next" -gt "$END" ] && break
  m=$(( (next / 60) % 60 ))
  if [ $(( m % 15 )) -eq 0 ]; then KIND=full; else KIND=light; fi
  sleep $(( next - now ))
done
