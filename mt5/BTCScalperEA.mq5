//+------------------------------------------------------------------+
//| BTCScalperEA.mq5 - سكالب بيتكوين (شراء + بيع، 24/7)               |
//| نفس منطق M1ScalperEA: شمعة قوية كتسد فوق أعلى/أدنى N شموع.         |
//| الفرق: السبريد وATR بالنسبة المئوية (ماشي دولار) + فريم قابل للتغيير. |
//| نتائج باكتيست ديالي (yfinance، 1 BTC): فريم 1د خاسر فكولشي         |
//| (-2300$ حتى -15000$). فريم 5د: غير تركيبة وحدة رابحة (N=10، بلا     |
//| فلتر، SL=3 ATR، TP=3 ATR) وهي مختارة من نفس البيانات = ماشي دليل.   |
//| جربها فـStrategy Tester (Every tick based on real ticks) وبدل       |
//| الفريم. ديمو فقط، ما كاينش ضمان ربح.                               |
//| 0.01 لوت فBTC عادة = 0.01 بيتكوين (حوالي 475$ نوتيونال).           |
//+------------------------------------------------------------------+
#property strict
#include <Trade/Trade.mqh>

input ENUM_TIMEFRAMES TF   = PERIOD_M5; // الفريم (جرب PERIOD_M1 و M5)
input double Lots          = 0.01;   // اللوت (كيتقرب لأقرب خطوة مسموحة)
input int    BreakN        = 10;     // الإغلاق خاصو يكسر أعلى/أدنى آخر N شموع
input double BodyMin       = 0.60;   // أصغر نسبة جسم/مدى الشمعة
input bool   UseTrend      = false;  // فلتر EMA (فالباكتيست الأحسن كان طافي)
input int    EmaFast       = 20;
input int    EmaSlow       = 50;
input double SL_ATR        = 3.0;    // الستوب = × ATR(14)
input double TP_ATR        = 3.0;    // الهدف = × ATR(14)
input double BreakEvenATR  = 0.0;    // نقل الستوب للدخول بعد ربح × ATR (0 = طفي)
input double MinATRPct     = 0.03;   // ما ندخلش إلا ATR/السعر % أكبر من هادشي (سوق ميت)
input double MaxSpreadPct  = 0.02;   // أقصى سبريد % من السعر
input int    CooldownBars  = 3;      // شموع الراحة من بعد كل صفقة
input int    MaxPerDay     = 40;     // أقصى صفقات فاليوم
input double MaxDailyLoss  = 0.0;    // إيقاف اليوم إلا الخسارة وصلات هاد المبلغ (0 = طفي)
input ulong  Magic         = 550055;

CTrade trade;
int hAtr, hF, hS;
datetime lastBar = 0, lastTradeBar = 0;
int perDay = 0, dayKey = -1;
double dayStartBal = 0;

double NormLots(double v)
{
   double mn = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), mx = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX), st = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(st <= 0) st = mn;
   v = MathFloor(v / st + 1e-9) * st;
   return MathMax(mn, MathMin(mx, v));
}

int OnInit()
{
   trade.SetExpertMagicNumber(Magic);
   hAtr = iATR(_Symbol, TF, 14);
   hF = iMA(_Symbol, TF, EmaFast, 0, MODE_EMA, PRICE_CLOSE);
   hS = iMA(_Symbol, TF, EmaSlow, 0, MODE_EMA, PRICE_CLOSE);
   PrintFormat("BTCScalper: لوت فعلي %.2f | حجم العقد %.4f | min lot %.4f", NormLots(Lots), SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE), SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN));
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

   datetime bar = iTime(_Symbol, TF, 0);
   if(bar == lastBar) return;          // مرة وحدة فكل شمعة 1د جديدة
   lastBar = bar;

   MqlDateTime dt; TimeToStruct(TimeCurrent(), dt);
   if(dt.day_of_year != dayKey) { dayKey = dt.day_of_year; perDay = 0; dayStartBal = AccountInfoDouble(ACCOUNT_BALANCE); }
   if(MaxDailyLoss > 0 && dayStartBal - AccountInfoDouble(ACCOUNT_EQUITY) >= MaxDailyLoss) return;
   if(perDay >= MaxPerDay || HasPos()) return;
   if((bar - lastTradeBar) / PeriodSeconds(TF) < CooldownBars) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   if((ask - bid) / ask * 100.0 > MaxSpreadPct || atr / ask * 100.0 < MinATRPct) return;

   double o = iOpen(_Symbol, TF, 1), c = iClose(_Symbol, TF, 1), h = iHigh(_Symbol, TF, 1), l = iLow(_Symbol, TF, 1);
   double rng = h - l;
   if(rng <= 0 || MathAbs(c - o) / rng < BodyMin) return;

   double hh = -1e18, ll = 1e18;
   for(int s = 2; s <= BreakN + 1; s++) { hh = MathMax(hh, iHigh(_Symbol, TF, s)); ll = MathMin(ll, iLow(_Symbol, TF, s)); }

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
      if(trade.Buy(NormLots(Lots), _Symbol, ask, NormalizeDouble(ask - SL_ATR * atr, _Digits), NormalizeDouble(ask + TP_ATR * atr, _Digits), "BTC buy")) { perDay++; lastTradeBar = bar; }
   }
   else if(c < o && c < ll && dnTrend)
   {
      if(trade.Sell(NormLots(Lots), _Symbol, bid, NormalizeDouble(bid + SL_ATR * atr, _Digits), NormalizeDouble(bid - TP_ATR * atr, _Digits), "BTC sell")) { perDay++; lastTradeBar = bar; }
   }
}
//+------------------------------------------------------------------+
