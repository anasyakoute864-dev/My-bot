//+------------------------------------------------------------------+
//| GoldPullEA.mq5 v1.00 - الذهب: تراجع فاتجاه صاعد (شراء فقط، H1)    |
//| الشرط: EMA50 > EMA200 + RSI(14) فالشمعة اللي قبل < 35 + شمعة صاعدة |
//| صفقة وحدة، ستوب 4 ATR، هدف 1 ATR. هو نفس لي كيبعث فتلغرام (تجريبي)|
//| باكتيست GC=F 730 يوم: 101 صفقة، 85% ربح. ماشي ضمان.               |
//+------------------------------------------------------------------+
#property copyright "demo"
#property version   "1.00"
#property strict
#include <Trade/Trade.mqh>

input double InpLot          = 0.01;   // اللوت
input double InpSL_ATR       = 4.0;    // الستوب = هاد الرقم x ATR(H1)
input double InpTP_ATR       = 1.0;    // الهدف = هاد الرقم x ATR(H1)
input double InpRSI          = 35.0;   // RSI تحت هادا فالشمعة اللي قبل
input int    InpCooldownH    = 3;      // راحة بعد سد صفقة (ساعات)
input int    InpMaxSpreadPts = 100;    // أقصى سبريد
input double InpMarginKeepPct= 50;     // خلي هاد % من الإكويتي مارجن حر
input long   InpMagic        = 770035;

CTrade   trade;
int      hE50, hE200, hRSI, hATR;
datetime g_lastBar = 0;

double B(int h, int shift) { double b[]; if(CopyBuffer(h, 0, shift, 1, b) != 1) return EMPTY_VALUE; return b[0]; }

bool HavePos()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) == InpMagic && PositionGetString(POSITION_SYMBOL) == _Symbol) return true;
   }
   return false;
}

bool InCooldown()
{
   if(!HistorySelect(TimeCurrent() - (InpCooldownH + 1) * 3600, TimeCurrent() + 60)) return false;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong tk = HistoryDealGetTicket(i);
      if(HistoryDealGetInteger(tk, DEAL_MAGIC) != InpMagic) continue;
      if(HistoryDealGetInteger(tk, DEAL_ENTRY) != DEAL_ENTRY_OUT) continue;
      if(TimeCurrent() - (datetime)HistoryDealGetInteger(tk, DEAL_TIME) < InpCooldownH * 3600) return true;
   }
   return false;
}

int OnInit()
{
   hE50  = iMA(_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   hE200 = iMA(_Symbol, PERIOD_H1, 200, 0, MODE_EMA, PRICE_CLOSE);
   hRSI  = iRSI(_Symbol, PERIOD_H1, 14, PRICE_CLOSE);
   hATR  = iATR(_Symbol, PERIOD_H1, 14);
   if(hE50 == INVALID_HANDLE || hE200 == INVALID_HANDLE || hRSI == INVALID_HANDLE || hATR == INVALID_HANDLE) return INIT_FAILED;
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   trade.SetTypeFillingBySymbol(_Symbol);
   Print("GoldPullEA جاهز: كيتسنى شمعة H1 جديدة وشروط التراجع");
   return INIT_SUCCEEDED;
}

void OnTick()
{
   datetime bar = iTime(_Symbol, PERIOD_H1, 0);
   if(bar == 0 || bar == g_lastBar) return;
   g_lastBar = bar;                         // كنقيّمو مرة وحدة فكل ساعة

   if(!MQLInfoInteger(MQL_TRADE_ALLOWED) || !TerminalInfoInteger(TERMINAL_TRADE_ALLOWED)) { Print("Algo Trading مسدود"); return; }
   if(HavePos()) return;
   if(InCooldown()) { Print("راحة بعد صفقة"); return; }
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) { Print("السبريد كبير"); return; }

   double e50 = B(hE50, 1), e200 = B(hE200, 1), rsiPrev = B(hRSI, 2), atr = B(hATR, 1);
   if(e50 == EMPTY_VALUE || e200 == EMPTY_VALUE || rsiPrev == EMPTY_VALUE || atr == EMPTY_VALUE || atr <= 0) return;
   double o1 = iOpen(_Symbol, PERIOD_H1, 1), c1 = iClose(_Symbol, PERIOD_H1, 1);

   PrintFormat("تقييم H1: EMA50 %s EMA200 | RSI(قبل)=%.1f | شمعة %s", e50 > e200 ? ">" : "<", rsiPrev, c1 > o1 ? "صاعدة" : "نازلة");
   if(!(e50 > e200 && rsiPrev < InpRSI && c1 > o1)) return;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double minDist = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   double sl = NormalizeDouble(ask - InpSL_ATR * atr, _Digits), tp = NormalizeDouble(ask + InpTP_ATR * atr, _Digits);
   if(ask - sl <= minDist || tp - ask <= minDist) { Print("المسافات صغيرة على قواعد البروكر"); return; }
   double m = 0;
   if(!OrderCalcMargin(ORDER_TYPE_BUY, _Symbol, InpLot, ask, m) || AccountInfoDouble(ACCOUNT_MARGIN_FREE) - m < AccountInfoDouble(ACCOUNT_EQUITY) * InpMarginKeepPct / 100.0)
   { Print("المارجن ما كيكفيش"); return; }
   if(trade.Buy(InpLot, _Symbol, 0, sl, tp, "GoldPull"))
      PrintFormat("شراء @ %.2f | SL %.2f (خسارة تقريبية %.1f$) | TP %.2f (ربح تقريبي %.1f$)", ask, sl, (ask - sl) * InpLot * 100, tp, (tp - ask) * InpLot * 100);
   else Print("رفض البروكر: ", trade.ResultRetcodeDescription());
}
//+------------------------------------------------------------------+
