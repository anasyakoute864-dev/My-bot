//+------------------------------------------------------------------+
//| BasketEA.mq5 v4.00 - دفعة صفقات مع الشموع (M1 + M5)               |
//| - ملي شمعة M1 وشمعة M5 يمشيو فنفس الاتجاه: كيفتح دفعة (8 صفقات)    |
//| - كل صفقة عندها ستوب خسارة خاص بها                                 |
//| - ملي المجموع يربح: كيسد الكل (وكيتبع القمة شوية) وكيعاود يفتح فورا|
//| - قواعد: سبريد، stops level، مارجن، حد يومي، حد خسارة للدفعة       |
//+------------------------------------------------------------------+
#property copyright "demo"
#property version   "4.00"
#property strict
#include <Trade/Trade.mqh>

input double InpLot             = 0.01;   // لوت لكل صفقة
input int    InpBatch           = 8;      // عدد الصفقات فكل دفعة
input double InpPerTradeLossUSD = 1.50;   // ستوب الخسارة لكل صفقة بالدولار
input double InpBasketTpUSD     = 1.00;   // ربح المجموع (صافي) باش يبدا يسد
input double InpGiveBackUSD     = 0.30;   // كيسد ملي الربح ينقص هاد المبلغ من القمة
input double InpMaxTpUSD        = 5.00;   // سد الكل نهائيا فهاد الربح
input double InpBasketMaxLoss   = 6.00;   // سد الكل ملي خسارة الدفعة توصل هنا
input double InpDailyLossUSD    = 12.0;   // حد الخسارة اليومي (0 = بلا)
input int    InpMaxSpreadPts    = 100;    // أقصى سبريد
input double InpMarginKeepPct   = 50;     // خلي على الأقل هاد % من الإكويتي مارجن حر
input int    InpCooldownSec     = 3;      // راحة بعد ربح (ثواني)
input int    InpLossCooldownSec = 60;     // راحة بعد خسارة (ثواني)
input long   InpMagic           = 770033;

CTrade   trade;
double   g_peak = 0;
datetime g_pauseUntil = 0;

double PerUSD()
{
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE), ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   return (tv > 0 && ts > 0) ? InpLot * tv / ts : 0;
}

double NormLot()
{
   double mn = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), mx = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX), st = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double l = InpLot;
   if(st > 0) l = MathFloor(l / st + 1e-9) * st;
   return MathMax(mn, MathMin(mx, l));
}

int Dir(ENUM_TIMEFRAMES tf)   // اتجاه آخر شمعة مسدودة
{
   double o = iOpen(_Symbol, tf, 1), c = iClose(_Symbol, tf, 1);
   if(c > o) return 1;
   if(c < o) return -1;
   return 0;
}

void Scan(int &n, double &pl)
{
   n = 0; pl = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      n++;
      pl += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
}

void CloseAll(string why, bool loss)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(!trade.PositionClose(tk)) PrintFormat("فشل السد #%I64u خطأ %d", tk, GetLastError());
   }
   PrintFormat("سدينا الدفعة: %s", why);
   g_peak = 0;
   g_pauseUntil = TimeCurrent() + (loss ? InpLossCooldownSec : InpCooldownSec);
}

double TodayPL()
{
   MqlDateTime d; TimeToStruct(TimeCurrent(), d); d.hour = 0; d.min = 0; d.sec = 0;
   if(!HistorySelect(StructToTime(d), TimeCurrent() + 60)) return 0;
   double pl = 0;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong tk = HistoryDealGetTicket(i);
      if(HistoryDealGetInteger(tk, DEAL_MAGIC) != InpMagic) continue;
      if(HistoryDealGetInteger(tk, DEAL_ENTRY) != DEAL_ENTRY_OUT) continue;
      pl += HistoryDealGetDouble(tk, DEAL_PROFIT) + HistoryDealGetDouble(tk, DEAL_COMMISSION) + HistoryDealGetDouble(tk, DEAL_SWAP);
   }
   return pl;
}

bool MarginOK(bool buy, double lot, double price)
{
   double m = 0;
   if(!OrderCalcMargin(buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, m)) return false;
   double free = AccountInfoDouble(ACCOUNT_MARGIN_FREE), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   return (free - m) >= eq * InpMarginKeepPct / 100.0;
}

void OpenBatch(int dir)
{
   double per = PerUSD(); if(per <= 0) return;
   double lot = NormLot();
   double pt = _Point;
   double minDist = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * pt;
   double slDist = InpPerTradeLossUSD / per;                 // مسافة الستوب بالسعر
   int opened = 0;
   for(int k = 0; k < InpBatch; k++)
   {
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      bool buy = (dir > 0);
      double price = buy ? ask : bid;
      if(slDist <= minDist + (ask - bid)) { Print("ستوب الصفقة صغير بزاف على قواعد البروكر، كبّر InpPerTradeLossUSD"); break; }
      if(!MarginOK(buy, lot, price)) { Print("المارجن ما كيكفيش باش نزيدو صفقات"); break; }
      double sl = NormalizeDouble(buy ? price - slDist : price + slDist, _Digits);
      bool ok = buy ? trade.Buy(lot, _Symbol, 0, sl, 0, "Batch B") : trade.Sell(lot, _Symbol, 0, sl, 0, "Batch S");
      if(!ok) { PrintFormat("رفض البروكر: %s", trade.ResultRetcodeDescription()); break; }
      opened++;
   }
   if(opened > 0) PrintFormat("فتحنا %d صفقة %s", opened, dir > 0 ? "شراء" : "بيع");
}

int OnInit()
{
   if(!MQLInfoInteger(MQL_TRADE_ALLOWED) || !TerminalInfoInteger(TERMINAL_TRADE_ALLOWED))
      Print("تنبيه: التداول الآلي ما مفعلش (Algo Trading)");
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   trade.SetTypeFillingBySymbol(_Symbol);
   return INIT_SUCCEEDED;
}

void OnTick()
{
   int n; double pl;
   Scan(n, pl);

   // 1) إدارة الدفعة (كل tick)
   if(n > 0)
   {
      if(pl <= -InpBasketMaxLoss) { CloseAll(StringFormat("خسارة %.2f$", pl), true); return; }
      if(pl >= InpMaxTpUSD)       { CloseAll(StringFormat("ربح كبير %.2f$", pl), false); return; }
      if(pl >= InpBasketTpUSD)
      {
         if(pl > g_peak) g_peak = pl;
         if(pl <= g_peak - InpGiveBackUSD) { CloseAll(StringFormat("ربح %.2f$ (قمة %.2f$)", pl, g_peak), false); return; }
      }
      return;   // دفعة مفتوحة: ما نزيدوش
   }
   g_peak = 0;

   // 2) القواعد قبل الفتح
   if(!MQLInfoInteger(MQL_TRADE_ALLOWED) || !TerminalInfoInteger(TERMINAL_TRADE_ALLOWED)) return;
   if(SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE) != SYMBOL_TRADE_MODE_FULL) return;
   if(TimeCurrent() < g_pauseUntil) return;
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) return;
   if(InpDailyLossUSD > 0 && TodayPL() <= -InpDailyLossUSD) return;

   // 3) الاتجاه: شمعة M1 وشمعة M5 فنفس الجهة
   int d1 = Dir(PERIOD_M1), d5 = Dir(PERIOD_M5);
   if(d1 == 0 || d1 != d5) return;
   OpenBatch(d1);
}
//+------------------------------------------------------------------+
