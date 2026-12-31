//+------------------------------------------------------------------+
//| ScalpPowerEA.mq5 v1.20 - على أساس الفيديو (Scalping power Bot)    |
//| - دخول أثناء الشمعة (ماشي بعد ما تسد)، بخطوة صغيرة فاتجاه الحركة   |
//| - صفقة جديدة كل ما يمشي السعر خطوة، وكل صفقة عندها ستوب متحرك     |
//| - ما كاين لا دفعات لا سد جماعي: كل صفقة كتسد بستوبها الخاص          |
//| - فقط قواعد الأمان: سبريد، مارجن، stops level، حد يومي             |
//+------------------------------------------------------------------+
#property copyright "demo"
#property version   "1.20"
#property strict
#include <Trade/Trade.mqh>

input double InpLot            = 0.01;   // لوت لكل صفقة
input double InpStepUSD        = 0.25;   // صفقة جديدة كل ما يمشي السعر هاد الخطوة
input double InpFirstMoveUSD   = 0.20;   // أول دخول: حركة السعر من فتحة شمعة M1 الحالية
input double InpStartSLUSD     = 0.60;   // الستوب الأول لكل صفقة (بالسعر، خاصو يكون > stops level + السبريد)
input double InpTakeProfitUSD  = 0.50;   // هدف الربح لكل صفقة: كتسد وحدها ملي تربح هادا (0 = بلا)
input double InpQuickCloseUSD   = 0.40;   // سد أي صفقة ملي تربح هاد المسافة (بالسعر)، صغيرة ولا كبيرة. 0 = بلا
input double InpTrailStartUSD  = 0.25;   // ملي الصفقة تربح هادا كيبدا الستوب يتبع
input double InpTrailUSD       = 0.22;   // مسافة الستوب المتحرك وراء السعر
input int    InpMaxOpen        = 10;     // أقصى صفقات مفتوحة
input double InpDailyLossUSD   = 10.0;   // حد الخسارة اليومي (0 = بلا)
input int    InpMaxSpreadPts   = 100;    // أقصى سبريد
input double InpMarginKeepPct  = 50;     // خلي هاد % من الإكويتي مارجن حر
input long   InpMagic          = 770034;

CTrade   trade;
datetime g_lastLog = 0;
void Why(string m){ if(TimeCurrent() - g_lastLog >= 30){ g_lastLog = TimeCurrent(); Print("ما فتحش حيت: ", m);} }

double NormLot()
{
   double mn = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), mx = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX), st = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double l = InpLot;
   if(st > 0) l = MathFloor(l / st + 1e-9) * st;
   return MathMax(mn, MathMin(mx, l));
}

bool MarginOK(bool buy, double lot, double price)
{
   double m = 0;
   if(!OrderCalcMargin(buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lot, price, m)) return false;
   return (AccountInfoDouble(ACCOUNT_MARGIN_FREE) - m) >= AccountInfoDouble(ACCOUNT_EQUITY) * InpMarginKeepPct / 100.0;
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

// ستوب متحرك لكل صفقة
void TrailAll()
{
   double minDist = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      double op = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
      if(InpQuickCloseUSD > 0)
      {
         bool isBuy = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY);
         double gain = isBuy ? bid - op : op - ask;
         if(gain >= InpQuickCloseUSD) { if(trade.PositionClose(tk)) PrintFormat("سدينا على ربح %.2f", gain); continue; }
      }
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY)
      {
         if(bid - op < InpTrailStartUSD) continue;
         double ns = NormalizeDouble(bid - InpTrailUSD, _Digits);
         if((sl == 0 || ns > sl) && ns < bid - minDist) trade.PositionModify(tk, ns, tp);
      }
      else
      {
         if(op - ask < InpTrailStartUSD) continue;
         double ns = NormalizeDouble(ask + InpTrailUSD, _Digits);
         if((sl == 0 || ns < sl) && ns > ask + minDist) trade.PositionModify(tk, ns, tp);
      }
   }
}

bool OpenOne(bool buy)
{
   double lot = NormLot();
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double minDist = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   double price = buy ? ask : bid;
   if(InpStartSLUSD <= minDist + (ask - bid)) { Why("InpStartSLUSD صغير على قواعد البروكر، كبّرو"); return false; }
   if(!MarginOK(buy, lot, price)) { Why("المارجن ما كيكفيش"); return false; }
   double sl = NormalizeDouble(buy ? price - InpStartSLUSD : price + InpStartSLUSD, _Digits);
   double tp = 0;
   if(InpTakeProfitUSD > minDist) tp = NormalizeDouble(buy ? price + InpTakeProfitUSD : price - InpTakeProfitUSD, _Digits);
   bool ok = buy ? trade.Buy(lot, _Symbol, 0, sl, tp, "SP B") : trade.Sell(lot, _Symbol, 0, sl, tp, "SP S");
   if(!ok) Print("رفض البروكر: ", trade.ResultRetcodeDescription());
   return ok;
}

int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   trade.SetTypeFillingBySymbol(_Symbol);
   return INIT_SUCCEEDED;
}

void OnTick()
{
   TrailAll();

   // الصفقات الحالية: الاتجاه وآخر سعر دخول
   int n = 0, pdir = 0; double ext = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      n++;
      double po = PositionGetDouble(POSITION_PRICE_OPEN);
      int dd = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY) ? 1 : -1;
      if(pdir == 0) { pdir = dd; ext = po; }
      else if(dd == pdir) ext = (dd > 0) ? MathMax(ext, po) : MathMin(ext, po);
   }

   // القواعد
   if(!MQLInfoInteger(MQL_TRADE_ALLOWED) || !TerminalInfoInteger(TERMINAL_TRADE_ALLOWED)) { Why("Algo Trading مسدود"); return; }
   if(SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE) != SYMBOL_TRADE_MODE_FULL) { Why("السوق مسدود"); return; }
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) { Why("السبريد كبير"); return; }
   if(InpDailyLossUSD > 0 && TodayPL() <= -InpDailyLossUSD) { Why("وصلنا حد الخسارة اليومي"); return; }
   if(n >= InpMaxOpen) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double o = iOpen(_Symbol, PERIOD_M1, 0);
   if(o <= 0) return;

   if(n == 0)
   {
      // أول دخول: السعر تحرك InpFirstMoveUSD من فتحة الشمعة الحالية
      if(bid - o >= InpFirstMoveUSD)      OpenOne(true);
      else if(o - bid >= InpFirstMoveUSD) OpenOne(false);
      else Why(StringFormat("تسنى حركة %.2f$ من فتحة M1 (دابا %.2f$)", InpFirstMoveUSD, bid - o));
   }
   else
   {
      // زيد صفقة كل خطوة فنفس الاتجاه
      if(pdir > 0 && ask >= ext + InpStepUSD) OpenOne(true);
      if(pdir < 0 && bid <= ext - InpStepUSD) OpenOne(false);
   }
}
//+------------------------------------------------------------------+
