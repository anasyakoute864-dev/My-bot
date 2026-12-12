//+------------------------------------------------------------------+
//| BTCVolumeEA.mq5 - سكالب بيتكوين بالفوليم + VWAP (شراء وبيع، 24/7)  |
//| 3 أنماط (Mode):                                                   |
//|  A = كسر بفوليم: شمعة قوية + RVOL عالي كتكسر آخر N + مع جهة VWAP   |
//|  B = رجعة لـVWAP مع الاتجاه (EMA50) بشمعة تأكيد وفوليم             |
//|  C = عكس بعد قمة فوليم: لمس VWAP±2σ وارتداد الشمعة                 |
//| الفوليم = tick volume ديال MT5 (حقيقي فالـTester).                |
//| باكتيستي (yfinance، فوليمو ناقص ف50% من الشموع = غير موثوق):       |
//| A و B تقريباً صفر/خاسرين، C خاسر فـ5د ورابح قليل فـ1د (59 صفقة     |
//| فقط، نصف ثاني خاسر). ما لقيتش ربح مؤكد. جربو فـStrategy Tester    |
//| بفوليم حقيقي وقارن الأنماط. ديمو فقط.                              |
//+------------------------------------------------------------------+
#property strict
#include <Trade/Trade.mqh>

enum EMode { MODE_A = 0, MODE_B = 1, MODE_C = 2 };
input EMode  Mode          = MODE_A;
input ENUM_TIMEFRAMES TF   = PERIOD_M5;
input double Lots          = 0.01;
input int    BreakN        = 10;     // (A) كسر آخر N شموع
input double BodyMin       = 0.50;   // (A) نسبة جسم الشمعة
input double RVolMin       = 1.5;    // أقل فوليم نسبي (فوليم/متوسط 20)؛ C جرب 2.5
input int    EmaSlow       = 50;     // (B) فلتر الاتجاه
input double BandSD        = 2.0;    // (C) عرض باند VWAP بالانحراف المعياري
input double SL_ATR        = 1.0;
input double TP_ATR        = 1.5;
input double MinATRPct     = 0.03;
input double MaxSpreadPct  = 0.02;
input int    CooldownBars  = 3;
input int    MaxPerDay     = 40;
input double MaxDailyLoss  = 0.0;
input ulong  Magic         = 550066;

CTrade trade;
int hAtr, hE;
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
   hE = iMA(_Symbol, TF, EmaSlow, 0, MODE_EMA, PRICE_CLOSE);
   return (hAtr == INVALID_HANDLE || hE == INVALID_HANDLE) ? INIT_FAILED : INIT_SUCCEEDED;
}
bool HasPos()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(PositionGetSymbol(i) == _Symbol && PositionGetInteger(POSITION_MAGIC) == (long)Magic) return true;
   return false;
}
// VWAP اليومي (من أول شمعة فاليوم) حتى الشمعة shift، مع الانحراف المعياري الموزون بالفوليم
bool Vwap(int shift, double &vwap, double &sd)
{
   datetime t = iTime(_Symbol, TF, shift);
   MqlDateTime m; TimeToStruct(t, m); m.hour = 0; m.min = 0; m.sec = 0;
   datetime d0 = StructToTime(m);
   double pv = 0, vv = 0, p2 = 0;
   for(int s = shift; s < shift + 1500; s++)
   {
      datetime ts = iTime(_Symbol, TF, s);
      if(ts == 0 || ts < d0) break;
      double tp = (iHigh(_Symbol, TF, s) + iLow(_Symbol, TF, s) + iClose(_Symbol, TF, s)) / 3.0;
      double v = (double)iVolume(_Symbol, TF, s);
      pv += tp * v; vv += v; p2 += tp * tp * v;
   }
   if(vv <= 0) return false;
   vwap = pv / vv;
   double var = p2 / vv - vwap * vwap;
   sd = var > 0 ? MathSqrt(var) : 0;
   return true;
}
double RVol()
{
   double sum = 0;
   for(int s = 2; s <= 21; s++) sum += (double)iVolume(_Symbol, TF, s);
   double avg = sum / 20.0;
   return avg > 0 ? (double)iVolume(_Symbol, TF, 1) / avg : 0;
}
void OnTick()
{
   datetime bar = iTime(_Symbol, TF, 0);
   if(bar == lastBar) return;
   lastBar = bar;

   double a[1], e[1];
   if(CopyBuffer(hAtr, 0, 1, 1, a) != 1 || a[0] <= 0 || CopyBuffer(hE, 0, 1, 1, e) != 1) return;
   double atr = a[0];

   MqlDateTime dt; TimeToStruct(TimeCurrent(), dt);
   if(dt.day_of_year != dayKey) { dayKey = dt.day_of_year; perDay = 0; dayStartBal = AccountInfoDouble(ACCOUNT_BALANCE); }
   if(MaxDailyLoss > 0 && dayStartBal - AccountInfoDouble(ACCOUNT_EQUITY) >= MaxDailyLoss) return;
   if(perDay >= MaxPerDay || HasPos()) return;
   if((bar - lastTradeBar) / PeriodSeconds(TF) < CooldownBars) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   if((ask - bid) / ask * 100.0 > MaxSpreadPct || atr / ask * 100.0 < MinATRPct) return;

   double o = iOpen(_Symbol, TF, 1), c = iClose(_Symbol, TF, 1), h = iHigh(_Symbol, TF, 1), l = iLow(_Symbol, TF, 1);
   double rng = h - l;
   if(rng <= 0) return;
   double vw, sd;
   if(!Vwap(1, vw, sd)) return;
   double rv = RVol();
   if(rv < RVolMin) return;

   int side = 0;
   if(Mode == MODE_A)
   {
      if(MathAbs(c - o) / rng < BodyMin) return;
      double hh = -1e18, ll = 1e18;
      for(int s = 2; s <= BreakN + 1; s++) { hh = MathMax(hh, iHigh(_Symbol, TF, s)); ll = MathMin(ll, iLow(_Symbol, TF, s)); }
      if(c > o && c > hh && c > vw) side = 1;
      else if(c < o && c < ll && c < vw) side = -1;
   }
   else if(Mode == MODE_B)
   {
      double pl = iLow(_Symbol, TF, 2), ph = iHigh(_Symbol, TF, 2), pvw, psd;
      if(!Vwap(2, pvw, psd)) return;
      if(c > vw && c > e[0] && pl <= pvw + 0.2 * atr && c > o) side = 1;
      else if(c < vw && c < e[0] && ph >= pvw - 0.2 * atr && c < o) side = -1;
   }
   else
   {
      double pos = (c - l) / rng;
      if(sd > 0 && l < vw - BandSD * sd && pos > 0.6) side = 1;
      else if(sd > 0 && h > vw + BandSD * sd && pos < 0.4) side = -1;
   }
   if(side == 0) return;

   double lots = NormLots(Lots);
   if(side == 1)
   { if(trade.Buy(lots, _Symbol, ask, NormalizeDouble(ask - SL_ATR * atr, _Digits), NormalizeDouble(ask + TP_ATR * atr, _Digits), "BTCVol buy")) { perDay++; lastTradeBar = bar; } }
   else
   { if(trade.Sell(lots, _Symbol, bid, NormalizeDouble(bid + SL_ATR * atr, _Digits), NormalizeDouble(bid - TP_ATR * atr, _Digits), "BTCVol sell")) { perDay++; lastTradeBar = bar; } }
}
//+------------------------------------------------------------------+
