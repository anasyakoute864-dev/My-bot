//+------------------------------------------------------------------+
//| BTCExhaustionEA.mq5 v1.01 - تشبع RSI + VWAP + فوليوم (BTC)         |
//| نسخة مصلحة من BTC_Scalper_VWAP_RSI:                                 |
//| - كيقيّم على الشمعة المسدودة (ماشي الشمعة لي مازال كتتكون)          |
//| - نوع التنفيذ (filling) كيتختار بوحدو حسب البروكر                   |
//| - SL/TP بالدولار (ماشي بالنقاط)، فلتر سبريد، فحص مارجن              |
//| - كيكتب فـ Experts علاش دخل/ما دخلش فكل شمعة                        |
//+------------------------------------------------------------------+
#property copyright "demo"
#property version   "1.01"
#property strict
#include <Trade/Trade.mqh>

input group "=== الصفقات ==="
input double InpLot            = 0.01;    // اللوت
input int    InpMaxOpen        = 3;       // أقصى صفقات مفتوحة
input double InpSL_USD         = 150.0;   // الستوب بالدولار (سعر BTC)
input double InpTP_USD         = 250.0;   // الهدف بالدولار
input double InpStep_USD       = 50.0;    // أقل مسافة بين صفقتين
input double InpMaxSpreadUSD   = 40.0;    // ما يدخلش إلا كان السبريد أكبر
input double InpMarginKeepPct  = 50.0;    // خلي هاد % من الإكويتي مارجن حر
input long   InpMagic          = 888999;

input group "=== المؤشرات ==="
input ENUM_TIMEFRAMES InpTF    = PERIOD_M15; // الفريم اللي كيتحلل
input int    InpRSI            = 14;
input double InpOB             = 70.0;    // تشبع شرائي (بيع)
input double InpOS             = 30.0;    // تشبع بيعي (شراء)
input bool   InpUseVWAP        = true;    // شرط VWAP
input int    InpVWAP           = 50;
input bool   InpUseVolume      = true;    // شرط الفوليوم
input int    InpVolMA          = 20;
input double InpVolMult        = 1.2;     // فوليوم الشمعة > متوسط x هاد الرقم
input double InpTrendK         = 5.0;     // فلتر الاتجاه: ما نشريش إلا كان السعر تحت EMA200 بأكثر من K x ATR (0 = بلا)

CTrade   trade;
int      hRSI, hEMA, hATR;
datetime g_bar = 0;

double B(int h, int shift) { double b[]; if(CopyBuffer(h, 0, shift, 1, b) != 1) return EMPTY_VALUE; return b[0]; }

int OnInit()
{
   hRSI = iRSI(_Symbol, InpTF, InpRSI, PRICE_CLOSE);
   hEMA = iMA(_Symbol, InpTF, 200, 0, MODE_EMA, PRICE_CLOSE);
   hATR = iATR(_Symbol, InpTF, 14);
   if(hRSI == INVALID_HANDLE || hEMA == INVALID_HANDLE || hATR == INVALID_HANDLE) return INIT_FAILED;
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(50);
   trade.SetTypeFillingBySymbol(_Symbol);
   Print("BTCExhaustionEA جاهز. كيقيّم كل شمعة ", EnumToString(InpTF));
   return INIT_SUCCEEDED;
}

double Vwap(int from, int n)
{
   double spv = 0, sv = 0;
   for(int i = from; i < from + n; i++)
   {
      double tp = (iHigh(_Symbol, InpTF, i) + iLow(_Symbol, InpTF, i) + iClose(_Symbol, InpTF, i)) / 3.0;
      double v = (double)iTickVolume(_Symbol, InpTF, i);
      spv += tp * v; sv += v;
   }
   return sv > 0 ? spv / sv : 0;
}

int CountMine(double ask, double &minDist)
{
   int c = 0; minDist = DBL_MAX;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      c++;
      minDist = MathMin(minDist, MathAbs(ask - PositionGetDouble(POSITION_PRICE_OPEN)));
   }
   return c;
}

bool MarginOK(bool buy, double price)
{
   double m = 0;
   if(!OrderCalcMargin(buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, InpLot, price, m)) return false;
   return (AccountInfoDouble(ACCOUNT_MARGIN_FREE) - m) >= AccountInfoDouble(ACCOUNT_EQUITY) * InpMarginKeepPct / 100.0;
}

void OnTick()
{
   datetime bar = iTime(_Symbol, InpTF, 0);
   if(bar == 0 || bar == g_bar) return;
   g_bar = bar;                                   // مرة وحدة فكل شمعة جديدة

   if(!MQLInfoInteger(MQL_TRADE_ALLOWED) || !TerminalInfoInteger(TERMINAL_TRADE_ALLOWED)) { Print("Algo Trading مسدود"); return; }
   if(Bars(_Symbol, InpTF) < InpVWAP + InpVolMA + 10) { Print("الداتا ما كافيةش"); return; }

   double rsi = B(hRSI, 1), ema = B(hEMA, 1), atr = B(hATR, 1);
   if(rsi == EMPTY_VALUE || ema == EMPTY_VALUE || atr == EMPTY_VALUE || atr <= 0) return;
   double o = iOpen(_Symbol, InpTF, 1), c = iClose(_Symbol, InpTF, 1), h = iHigh(_Symbol, InpTF, 1), l = iLow(_Symbol, InpTF, 1);
   double vw = Vwap(1, InpVWAP);
   double vol = (double)iTickVolume(_Symbol, InpTF, 1), avg = 0;
   for(int i = 2; i <= InpVolMA + 1; i++) avg += (double)iTickVolume(_Symbol, InpTF, i);
   avg /= InpVolMA;
   double ratio = avg > 0 ? vol / avg : 0;

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   bool buyCand  = rsi <= InpOS, sellCand = rsi >= InpOB;
   bool buyFlow  = (c > o) || ((c - l) > (h - c));     // شمعة صاعدة أو ذيل سفلي طويل
   bool sellFlow = (c < o) || ((h - c) > (c - l));
   bool volOK = !InpUseVolume || ratio >= InpVolMult;
   bool buyVw  = !InpUseVWAP || c < vw, sellVw = !InpUseVWAP || c > vw;
   bool buyTr  = InpTrendK <= 0 || c > ema - InpTrendK * atr;
   bool sellTr = InpTrendK <= 0 || c < ema + InpTrendK * atr;

   PrintFormat("شمعة %s | RSI=%.1f | VWAP %s | فوليوم x%.2f | سبريد %.1f$", TimeToString(iTime(_Symbol, InpTF, 1)), rsi, c < vw ? "فوقو السعر" : "تحتو السعر", ratio, ask - bid);

   if(!buyCand && !sellCand) return;               // ما كاين تشبع
   if(ask - bid > InpMaxSpreadUSD) { PrintFormat("تشبع لكن السبريد %.1f$ كبير", ask - bid); return; }
   double minD; int n = CountMine(ask, minD);
   if(n >= InpMaxOpen) { Print("وصلنا أقصى عدد صفقات"); return; }
   if(n > 0 && minD < InpStep_USD) { Print("قريب من صفقة مفتوحة"); return; }

   double minStop = (double)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   if(InpSL_USD <= minStop || InpTP_USD <= minStop) { Print("SL/TP صغار على قواعد البروكر"); return; }

   if(buyCand)
   {
      if(!buyFlow) { Print("RSI تشبع بيعي، لكن الشمعة ما كتأكدش (ماشي صاعدة)"); return; }
      if(!buyVw)   { Print("RSI تشبع بيعي، لكن السعر فوق VWAP"); return; }
      if(!volOK)   { PrintFormat("RSI تشبع بيعي، لكن الفوليوم ضعيف x%.2f", ratio); return; }
      if(!buyTr)   { Print("فلتر الاتجاه: السعر بعيد تحت EMA200، ما نشريش"); return; }
      if(!MarginOK(true, ask)) { Print("المارجن ما كيكفيش"); return; }
      if(trade.Buy(InpLot, _Symbol, 0, NormalizeDouble(ask - InpSL_USD, _Digits), NormalizeDouble(ask + InpTP_USD, _Digits), "BTC Exh Buy"))
         PrintFormat("شراء @ %.2f", ask);
      else Print("رفض البروكر: ", trade.ResultRetcodeDescription());
   }
   else if(sellCand)
   {
      if(!sellFlow) { Print("RSI تشبع شرائي، لكن الشمعة ما كتأكدش (ماشي نازلة)"); return; }
      if(!sellVw)   { Print("RSI تشبع شرائي، لكن السعر تحت VWAP"); return; }
      if(!volOK)    { PrintFormat("RSI تشبع شرائي، لكن الفوليوم ضعيف x%.2f", ratio); return; }
      if(!sellTr)   { Print("فلتر الاتجاه: السعر بعيد فوق EMA200، ما نبيعش"); return; }
      if(!MarginOK(false, bid)) { Print("المارجن ما كيكفيش"); return; }
      if(trade.Sell(InpLot, _Symbol, 0, NormalizeDouble(bid + InpSL_USD, _Digits), NormalizeDouble(bid - InpTP_USD, _Digits), "BTC Exh Sell"))
         PrintFormat("بيع @ %.2f", bid);
      else Print("رفض البروكر: ", trade.ResultRetcodeDescription());
   }
}
//+------------------------------------------------------------------+
