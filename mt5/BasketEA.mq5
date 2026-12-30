//+------------------------------------------------------------------+
//| BasketEA.mq5 - سلة شراء وبيع: كيزيد أمر كل خطوة، كيسد الكل       |
//| ملي مجموع الربح يوصل الهدف، وكيسد الكل إلا الخسارة وصلات الحد.   |
//| تنبيه: الحد الأقصى للخسارة ماشي مضمون (سلبياج/قفزات الأخبار).     |
//+------------------------------------------------------------------+
#property copyright "demo"
#property version   "1.00"
#property strict
#include <Trade/Trade.mqh>

input double InpLot            = 0.01;   // لوت لكل أمر
input double InpStepUSD        = 0.80;   // الخطوة بين الأوامر (حركة السعر بالدولار)
input int    InpMaxPerSide     = 3;      // أقصى عدد أوامر شراء، ونفسو للبيع
input double InpBasketTpUSD    = 0.60;   // سد الكل ملي المجموع يوصل هاد الربح
input double InpBasketMaxLoss  = 2.50;   // سد الكل ملي الخسارة تفوت هاد المبلغ (1$ ما كتكفيش مع السبريد)
input double InpDailyLossUSD   = 5.0;    // حد الخسارة اليومي (0 = بلا حد)
input int    InpMaxSpreadPts   = 100;    // أقصى سبريد
input double InpEmergencyUSD   = 6.0;    // ستوب طوارئ لكل أمر فالسيرفر (إلا طفى الكمبيوتر). 0 = بلا
input long   InpMagic          = 770033;

CTrade trade;
double g_anchor = 0;

//+------------------------------------------------------------------+
double PerUSD()      // خسارة/ربح الأمر لكل 1$ حركة
{
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE), ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   return (tv > 0 && ts > 0) ? InpLot * tv / ts : 0;
}

void Scan(int &nb, int &ns, double &lowBuy, double &highSell, double &pl)
{
   nb = 0; ns = 0; lowBuy = DBL_MAX; highSell = 0; pl = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      double po = PositionGetDouble(POSITION_PRICE_OPEN);
      pl += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY)  { nb++; lowBuy = MathMin(lowBuy, po); }
      else                                                         { ns++; highSell = MathMax(highSell, po); }
   }
}

void CloseAll(string why)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(!trade.PositionClose(tk)) PrintFormat("فشل السد #%I64u خطأ %d", tk, GetLastError());
   }
   PrintFormat("سدينا السلة: %s", why);
   g_anchor = 0;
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

int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   return INIT_SUCCEEDED;
}

void OnTick()
{
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   int nb, ns; double lowBuy, highSell, pl;
   Scan(nb, ns, lowBuy, highSell, pl);

   // 1) إدارة السلة
   if(nb + ns > 0)
   {
      if(pl >= InpBasketTpUSD)      { CloseAll(StringFormat("ربح %.2f$", pl)); return; }
      if(pl <= -InpBasketMaxLoss)   { CloseAll(StringFormat("خسارة %.2f$", pl)); return; }
   }

   // 2) حماية
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) return;
   if(InpDailyLossUSD > 0 && TodayPL() <= -InpDailyLossUSD) return;
   double per = PerUSD(); if(per <= 0) return;
   double step = InpStepUSD;
   double mid = (ask + bid) / 2.0;
   if(g_anchor == 0) g_anchor = mid;

   double sl_b = 0, sl_s = 0, em = (InpEmergencyUSD > 0) ? InpEmergencyUSD / per : 0;

   // 3) أوامر الشراء: ملي السعر ينزل خطوة
   double refBuy = (nb > 0) ? lowBuy : g_anchor;
   if(nb < InpMaxPerSide && ask <= refBuy - step)
   {
      if(em > 0) sl_b = NormalizeDouble(ask - em, _Digits);
      if(trade.Buy(InpLot, _Symbol, 0, sl_b, 0, "Basket B")) PrintFormat("شراء @ %.2f (عدد الشراء %d)", ask, nb + 1);
   }
   // 4) أوامر البيع: ملي السعر يطلع خطوة
   double refSell = (ns > 0) ? highSell : g_anchor;
   if(ns < InpMaxPerSide && bid >= refSell + step)
   {
      if(em > 0) sl_s = NormalizeDouble(bid + em, _Digits);
      if(trade.Sell(InpLot, _Symbol, 0, sl_s, 0, "Basket S")) PrintFormat("بيع @ %.2f (عدد البيع %d)", bid, ns + 1);
   }
}
//+------------------------------------------------------------------+
