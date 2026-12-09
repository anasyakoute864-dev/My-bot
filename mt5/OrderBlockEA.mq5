//+------------------------------------------------------------------+
//| OrderBlockEA.mq5 - مناطق العرض/الطلب (Order Block) على M5         |
//| منطق الباكتيست: اندفاع >= K×ATR كيكسر قمة/قاع آخر 10 شموع، آخر    |
//| شمعة عكسية قبلو = المنطقة. أمر Limit فوسط المنطقة، ستوب تحت       |
//| المنطقة (إجباري)، هدف RR×المخاطرة. بلا تكديس، بلا مضاعفة.         |
//| باكتيست 59 يوم (ذهب): +95 نقطة فقط، النصف الأول خاسر. تجريبي!      |
//| جربو فـStrategy Tester (سنين) وبعدها ديمو. ما كاينش ضمان ربح.     |
//+------------------------------------------------------------------+
#property strict
#include <Trade/Trade.mqh>

input double Lots        = 0.01;   // لوت ثابت
input double K           = 2.0;    // قوة الاندفاع (× ATR)
input double RR          = 2.0;    // الهدف = RR × المخاطرة
input int    WaitBars    = 24;     // الأمر كيتمسح من بعد هاد العدد ديال شموع M5
input double SlBuf       = 0.3;    // البافر تحت/فوق المنطقة (× ATR)
input double MaxRiskATR  = 4.0;    // ما ندخلش إلا الستوب أكبر من هاد المرة × ATR
input double MaxSpread   = 0.60;   // أقصى سبريد بالدولار
input int    MaxPerDay   = 10;     // أقصى عدد أوامر فاليوم
input ulong  Magic       = 880033;

CTrade trade;
int hAtr;
datetime lastBar = 0;
int perDay = 0, dayKey = -1;

int OnInit()
{
   trade.SetExpertMagicNumber(Magic);
   hAtr = iATR(_Symbol, PERIOD_M5, 14);
   if(Period() != PERIOD_M5) Print("تنبيه: حطو الـEA على فريم M5");
   return hAtr == INVALID_HANDLE ? INIT_FAILED : INIT_SUCCEEDED;
}

bool Busy()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(PositionGetSymbol(i) == _Symbol && PositionGetInteger(POSITION_MAGIC) == (long)Magic) return true;
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong t = OrderGetTicket(i);
      if(OrderSelect(t) && OrderGetString(ORDER_SYMBOL) == _Symbol && OrderGetInteger(ORDER_MAGIC) == (long)Magic) return true;
   }
   return false;
}

void OnTick()
{
   datetime bar = iTime(_Symbol, PERIOD_M5, 0);
   if(bar == lastBar) return;
   lastBar = bar;

   MqlDateTime dt; TimeToStruct(TimeCurrent(), dt);
   if(dt.day_of_year != dayKey) { dayKey = dt.day_of_year; perDay = 0; }
   if(perDay >= MaxPerDay || Busy()) return;

   double a[1];
   if(CopyBuffer(hAtr, 0, 1, 1, a) != 1 || a[0] <= 0) return;
   double atr = a[0];
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   if(ask - bid > MaxSpread) return;

   // الشمعة 1 = آخر مسدودة (i)، الشموع 1..3 = i-2..i
   double lo3 = MathMin(iLow(_Symbol, PERIOD_M5, 1), MathMin(iLow(_Symbol, PERIOD_M5, 2), iLow(_Symbol, PERIOD_M5, 3)));
   double hi3 = MathMax(iHigh(_Symbol, PERIOD_M5, 1), MathMax(iHigh(_Symbol, PERIOD_M5, 2), iHigh(_Symbol, PERIOD_M5, 3)));
   if(hi3 - lo3 < K * atr) return;

   double c1 = iClose(_Symbol, PERIOD_M5, 1), o1 = iOpen(_Symbol, PERIOD_M5, 1);
   double prevHi = -1e18, prevLo = 1e18;
   for(int s = 4; s <= 13; s++) { prevHi = MathMax(prevHi, iHigh(_Symbol, PERIOD_M5, s)); prevLo = MathMin(prevLo, iLow(_Symbol, PERIOD_M5, s)); }

   datetime exp = TimeCurrent() + WaitBars * 300;

   if(c1 > prevHi && c1 > o1)            // اندفاع صاعد -> منطقة طلب (شراء)
   {
      int s = 3;
      while(s < 13 && iClose(_Symbol, PERIOD_M5, s) >= iOpen(_Symbol, PERIOD_M5, s)) s++;
      if(!(iClose(_Symbol, PERIOD_M5, s) < iOpen(_Symbol, PERIOD_M5, s) && iLow(_Symbol, PERIOD_M5, s) <= lo3 + _Point)) return;
      double zh = MathMax(iOpen(_Symbol, PERIOD_M5, s), iClose(_Symbol, PERIOD_M5, s));
      double zl = MathMin(iOpen(_Symbol, PERIOD_M5, s), iClose(_Symbol, PERIOD_M5, s));
      double lim = (zh + zl) / 2.0, sl = iLow(_Symbol, PERIOD_M5, s) - SlBuf * atr, risk = lim - sl;
      if(risk <= 0 || risk > MaxRiskATR * atr || lim >= ask) return;
      if(trade.BuyLimit(Lots, NormalizeDouble(lim, _Digits), _Symbol, NormalizeDouble(sl, _Digits), NormalizeDouble(lim + RR * risk, _Digits), ORDER_TIME_SPECIFIED, exp, "OB buy")) perDay++;
   }
   else if(c1 < prevLo && c1 < o1)       // اندفاع نازل -> منطقة عرض (بيع)
   {
      int s = 3;
      while(s < 13 && iClose(_Symbol, PERIOD_M5, s) <= iOpen(_Symbol, PERIOD_M5, s)) s++;
      if(!(iClose(_Symbol, PERIOD_M5, s) > iOpen(_Symbol, PERIOD_M5, s) && iHigh(_Symbol, PERIOD_M5, s) >= hi3 - _Point)) return;
      double zh = MathMax(iOpen(_Symbol, PERIOD_M5, s), iClose(_Symbol, PERIOD_M5, s));
      double zl = MathMin(iOpen(_Symbol, PERIOD_M5, s), iClose(_Symbol, PERIOD_M5, s));
      double lim = (zh + zl) / 2.0, sl = iHigh(_Symbol, PERIOD_M5, s) + SlBuf * atr, risk = sl - lim;
      if(risk <= 0 || risk > MaxRiskATR * atr || lim <= bid) return;
      if(trade.SellLimit(Lots, NormalizeDouble(lim, _Digits), _Symbol, NormalizeDouble(sl, _Digits), NormalizeDouble(lim - RR * risk, _Digits), ORDER_TIME_SPECIFIED, exp, "OB sell")) perDay++;
   }
}
//+------------------------------------------------------------------+
