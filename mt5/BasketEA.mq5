//+------------------------------------------------------------------+
//| BasketEA.mq5 v3.00 - سلة شراء وبيع                                |
//| - الخطوة كتتبدل مع حركة السوق (ATR)                               |
//| - كيسد الكل على الربح، وإلا كمل السعر كيخلي الربح يكبر (trailing)  |
//| - حد خسارة للسلة + حد يومي + وقاف مؤقت وقت القفزات/السبريد الكبير  |
//+------------------------------------------------------------------+
#property copyright "demo"
#property version   "3.00"
#property strict
#include <Trade/Trade.mqh>

input double InpLot            = 0.01;   // لوت لكل أمر
input double InpStepATR        = 0.50;   // الخطوة = هاد الرقم x ATR(M5)
input double InpMinStepUSD     = 0.40;   // أقل خطوة بالدولار (باش السبريد ما ياكلهاش)
input double InpMaxStepUSD     = 3.00;   // أكبر خطوة بالدولار
input int    InpMaxPerSide     = 3;      // أقصى أوامر فكل جهة
input double InpBasketTpUSD    = 0.40;   // من هنا كيبدا يتبع الربح
input double InpGiveBackUSD    = 0.15;   // كيسد ملي الربح ينقص هاد المبلغ من القمة
input double InpMaxTpUSD       = 3.00;   // سد الكل نهائيا فهاد الربح
input double InpBasketMaxLoss  = 1.00;   // سد الكل ملي الخسارة توصل هنا
input double InpDailyLossUSD   = 5.0;    // حد الخسارة اليومي (0 = بلا)
input int    InpMaxSpreadPts   = 100;    // أقصى سبريد
input double InpSpikeATR       = 2.5;    // وقف الأوامر الجديدة إلا شمعة M5 فاتت هاد الرقم x ATR
input int    InpCooldownMin    = 1;      // راحة بعد سد بخسارة (دقايق)
input int    InpReanchorMin    = 5;      // وقت فارغ: كنعاودو نحسبو نقطة البداية كل كم دقيقة
input double InpEmergencyUSD   = 6.0;    // ستوب طوارئ فالسيرفر لكل أمر (0 = بلا)
input long   InpMagic          = 770033;

CTrade   trade;
int      g_atr = INVALID_HANDLE;
double   g_anchor = 0, g_peak = 0;
datetime g_anchorT = 0, g_pauseUntil = 0;

double PerUSD()
{
   double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE), ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   return (tv > 0 && ts > 0) ? InpLot * tv / ts : 0;
}

double Atr(int shift = 1)
{
   double b[]; if(g_atr == INVALID_HANDLE) return 0;
   if(CopyBuffer(g_atr, 0, shift, 1, b) != 1) return 0;
   return b[0];
}

bool Spike(double atr)
{
   if(atr <= 0) return false;
   double h[], l[];
   if(CopyHigh(_Symbol, PERIOD_M5, 1, 1, h) != 1 || CopyLow(_Symbol, PERIOD_M5, 1, 1, l) != 1) return false;
   return (h[0] - l[0]) > InpSpikeATR * atr;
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
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) { nb++; lowBuy = MathMin(lowBuy, po); }
      else                                                        { ns++; highSell = MathMax(highSell, po); }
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
   PrintFormat("سدينا السلة: %s", why);
   g_anchor = 0; g_peak = 0;
   if(loss && InpCooldownMin > 0) g_pauseUntil = TimeCurrent() + InpCooldownMin * 60;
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
   g_atr = iATR(_Symbol, PERIOD_M5, 14);
   if(g_atr == INVALID_HANDLE) return INIT_FAILED;
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) { if(g_atr != INVALID_HANDLE) IndicatorRelease(g_atr); }

void OnTick()
{
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   int nb, ns; double lowBuy, highSell, pl;
   Scan(nb, ns, lowBuy, highSell, pl);

   // 1) إدارة السلة (كل tick)
   if(nb + ns > 0)
   {
      if(pl <= -InpBasketMaxLoss)  { CloseAll(StringFormat("خسارة %.2f$", pl), true); return; }
      if(pl >= InpMaxTpUSD)        { CloseAll(StringFormat("ربح كبير %.2f$", pl), false); return; }
      if(pl >= InpBasketTpUSD)
      {
         if(pl > g_peak) g_peak = pl;
         if(pl <= g_peak - InpGiveBackUSD) { CloseAll(StringFormat("ربح %.2f$ (قمة %.2f$)", pl, g_peak), false); return; }
      }
   }
   else g_peak = 0;

   // 2) شروط فتح أوامر جديدة
   if(TimeCurrent() < g_pauseUntil) return;
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) return;
   if(InpDailyLossUSD > 0 && TodayPL() <= -InpDailyLossUSD) return;
   double per = PerUSD(); if(per <= 0) return;
   double atr = Atr(); if(atr <= 0) return;
   if(Spike(atr)) return;
   if(pl >= InpBasketTpUSD) return;   // قريب من الربح: ما نزيدوش أوامر

   double step = MathMax(InpMinStepUSD, MathMin(InpMaxStepUSD, InpStepATR * atr));
   double mid = (ask + bid) / 2.0;
   if(nb + ns == 0 && (g_anchor == 0 || TimeCurrent() - g_anchorT >= InpReanchorMin * 60))
   { g_anchor = mid; g_anchorT = TimeCurrent(); }

   double em = (InpEmergencyUSD > 0) ? InpEmergencyUSD / per : 0;

   // أول أمر فورا: فاتجاه آخر شمعة M1 سالية (ما كيتسناش الحركة)
   if(nb + ns == 0)
   {
      double o1 = iOpen(_Symbol, PERIOD_M1, 1), c1 = iClose(_Symbol, PERIOD_M1, 1);
      bool up = (c1 >= o1);
      double sl0 = 0;
      if(up)  { if(em > 0) sl0 = NormalizeDouble(ask - em, _Digits); if(trade.Buy(InpLot, _Symbol, 0, sl0, 0, "Basket B0"))  PrintFormat("أول شراء @ %.2f", ask); }
      else    { if(em > 0) sl0 = NormalizeDouble(bid + em, _Digits); if(trade.Sell(InpLot, _Symbol, 0, sl0, 0, "Basket S0")) PrintFormat("أول بيع @ %.2f", bid); }
      return;
   }

   double refBuy = (nb > 0) ? lowBuy : g_anchor;
   if(nb < InpMaxPerSide && ask <= refBuy - step)
   {
      double sl = em > 0 ? NormalizeDouble(ask - em, _Digits) : 0;
      if(trade.Buy(InpLot, _Symbol, 0, sl, 0, "Basket B")) PrintFormat("شراء @ %.2f (%d) خطوة %.2f", ask, nb + 1, step);
   }
   double refSell = (ns > 0) ? highSell : g_anchor;
   if(ns < InpMaxPerSide && bid >= refSell + step)
   {
      double sl = em > 0 ? NormalizeDouble(bid + em, _Digits) : 0;
      if(trade.Sell(InpLot, _Symbol, 0, sl, 0, "Basket S")) PrintFormat("بيع @ %.2f (%d) خطوة %.2f", bid, ns + 1, step);
   }
}
//+------------------------------------------------------------------+
