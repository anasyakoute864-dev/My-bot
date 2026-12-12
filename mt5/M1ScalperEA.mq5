//+------------------------------------------------------------------+
//| M1ScalperEA.mq5 - سكالب على شمعة الدقيقة (شراء + بيع، 24/24)      |
//| شراء: شمعة 1د صاعدة قوية كتسد فوق أعلى N شموع (+ فلتر EMA).       |
//| بيع: العكس. ستوب وهدف بـATR، نقل للدخول، حد للسبريد.              |
//| تحذير: باكتيستي على 1د (8 أيام) كان خاسر (31-35% ربح). هاد الـEA   |
//| باش تجربو بيدك فـStrategy Tester (Every tick based on real ticks)  |
//| وتدير Optimization. ما كاينش ضمان ربح. ديمو/0.01 لوت قبل أي شي.   |
//+------------------------------------------------------------------+
#property strict
#include <Trade/Trade.mqh>

input double Lots          = 0.01;   // اللوت
input int    BreakN        = 10;     // الإغلاق خاصو يكسر أعلى/أدنى آخر N شموع
input double BodyMin       = 0.60;   // أصغر نسبة جسم/مدى الشمعة (تأكيد الشمعة)
input bool   UseTrend      = true;   // فلتر الاتجاه (EMA سريع/بطيء)
input int    EmaFast       = 20;
input int    EmaSlow       = 50;
input double SL_ATR        = 1.5;    // الستوب = × ATR(14)
input double TP_ATR        = 2.0;    // الهدف = × ATR(14)
input double BreakEvenATR  = 1.0;    // بعد هاد الربح (× ATR) الستوب للدخول (0 = طفي)
input double MinATR        = 0.30;   // ما ندخلش إلا ATR(1د) بالدولار أكبر من هادشي (سوق ميت)
input double MaxSpread     = 0.40;   // أقصى سبريد بالدولار
input int    CooldownBars  = 3;      // شموع الراحة من بعد كل صفقة
input int    MaxPerDay     = 60;     // أقصى صفقات فاليوم
input double MaxDailyLoss  = 0.0;    // إيقاف اليوم إلا الخسارة وصلات هاد المبلغ بالدولار (0 = طفي)
input int    StartHour     = 0;      // 24/24: 0 و24
input int    EndHour       = 24;
input ulong  Magic         = 550044;

CTrade trade;
int hAtr, hF, hS;
datetime lastBar = 0, lastTradeBar = 0;
int perDay = 0, dayKey = -1;
double dayStartBal = 0;

int OnInit()
{
   trade.SetExpertMagicNumber(Magic);
   hAtr = iATR(_Symbol, PERIOD_M1, 14);
   hF = iMA(_Symbol, PERIOD_M1, EmaFast, 0, MODE_EMA, PRICE_CLOSE);
   hS = iMA(_Symbol, PERIOD_M1, EmaSlow, 0, MODE_EMA, PRICE_CLOSE);
   if(Period() != PERIOD_M1) Print("تنبيه: حطو الـEA على فريم M1");
   return (hAtr == INVALID_HANDLE || hF == INVALID_HANDLE || hS == INVALID_HANDLE) ? INIT_FAILED : INIT_SUCCEEDED;
}

bool HasPos()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(PositionGetSymbol(i) == _Symbol && PositionGetInteger(POSITION_MAGIC) == (long)Magic) return true;
   return false;
}

void ManageBE(double atr)
{
   if(BreakEvenATR <= 0) return;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(PositionGetSymbol(i) != _Symbol || PositionGetInteger(POSITION_MAGIC) != (long)Magic) continue;
      double op = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
      bool buy = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY;
      double px = buy ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      double prof = buy ? px - op : op - px;
      bool done = buy ? sl >= op : (sl > 0 && sl <= op);
      if(prof >= BreakEvenATR * atr && !done)
         trade.PositionModify(PositionGetInteger(POSITION_TICKET), NormalizeDouble(op, _Digits), tp);
   }
}

void OnTick()
{
   double a[1];
   if(CopyBuffer(hAtr, 0, 1, 1, a) != 1 || a[0] <= 0) return;
   double atr = a[0];
   ManageBE(atr);

   datetime bar = iTime(_Symbol, PERIOD_M1, 0);
   if(bar == lastBar) return;          // مرة وحدة فكل شمعة 1د جديدة
   lastBar = bar;

   MqlDateTime dt; TimeToStruct(TimeCurrent(), dt);
   if(dt.day_of_year != dayKey) { dayKey = dt.day_of_year; perDay = 0; dayStartBal = AccountInfoDouble(ACCOUNT_BALANCE); }
   if(MaxDailyLoss > 0 && dayStartBal - AccountInfoDouble(ACCOUNT_EQUITY) >= MaxDailyLoss) return;
   if(perDay >= MaxPerDay || HasPos()) return;
   if(dt.hour < StartHour || dt.hour >= EndHour) return;
   if((bar - lastTradeBar) / 60 < CooldownBars) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   if(ask - bid > MaxSpread || atr < MinATR) return;

   double o = iOpen(_Symbol, PERIOD_M1, 1), c = iClose(_Symbol, PERIOD_M1, 1), h = iHigh(_Symbol, PERIOD_M1, 1), l = iLow(_Symbol, PERIOD_M1, 1);
   double rng = h - l;
   if(rng <= 0 || MathAbs(c - o) / rng < BodyMin) return;

   double hh = -1e18, ll = 1e18;
   for(int s = 2; s <= BreakN + 1; s++) { hh = MathMax(hh, iHigh(_Symbol, PERIOD_M1, s)); ll = MathMin(ll, iLow(_Symbol, PERIOD_M1, s)); }

   bool upTrend = true, dnTrend = true;
   if(UseTrend)
   {
      double f[1], sl2[1];
      if(CopyBuffer(hF, 0, 1, 1, f) != 1 || CopyBuffer(hS, 0, 1, 1, sl2) != 1) return;
      upTrend = f[0] > sl2[0] && c > sl2[0];
      dnTrend = f[0] < sl2[0] && c < sl2[0];
   }

   if(c > o && c > hh && upTrend)
   {
      if(trade.Buy(Lots, _Symbol, ask, NormalizeDouble(ask - SL_ATR * atr, _Digits), NormalizeDouble(ask + TP_ATR * atr, _Digits), "M1 buy")) { perDay++; lastTradeBar = bar; }
   }
   else if(c < o && c < ll && dnTrend)
   {
      if(trade.Sell(Lots, _Symbol, bid, NormalizeDouble(bid + SL_ATR * atr, _Digits), NormalizeDouble(bid - TP_ATR * atr, _Digits), "M1 sell")) { perDay++; lastTradeBar = bar; }
   }
}
//+------------------------------------------------------------------+
