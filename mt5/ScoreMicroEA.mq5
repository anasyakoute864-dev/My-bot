//+------------------------------------------------------------------+
//| ScoreMicroEA.mq5 - Score بخسارة قصوى بالدولار + صفقات متتالية     |
//| Market Structure + BOS + Sweep + FVG + Breakout + S/R + Fib      |
//| نقط: شراء >= MinScore ، بيع <= -(MinScore+SellExtra)             |
//| أسلوب scalp: ستوب 2.5 ATR ، 5 أهداف (0.75/1/1.5/2/2.5 ATR)      |
//| تنبيه: بدون الماكرو (FRED) وبدون فلتر الأخبار ديال البوت.        |
//| ماشي نسخة طبق الأصل، وماكاين حتى ضمان. جربو على ديمو.            |
//+------------------------------------------------------------------+
#property copyright "demo"
#property version   "1.10"
#property strict
#include <Trade/Trade.mqh>

input double InpLot          = 0.01;   // لوت لكل هدف (كل هدف = صفقة)
input int    InpTargets      = 1;      // عدد الأهداف/الصفقات (1..5) فوضع MaxLoss كيتحط 1
input double InpMaxLossUSD   = 0.89;   // أقصى خسارة للصفقة بالدولار (0 = ستوب ATR عادي)
input double InpTpUSD        = 1.0;    // الهدف بالدولار فوضع MaxLoss (0 = أهداف ATR)
input int    InpMaxPositions = 3;      // أقصى صفقات مفتوحة فنفس الوقت (متتالية)
input double InpDailyLossUSD = 3.0;    // إلا خسر هاد المبلغ اليوم يوقف حتى الغد (0 = بلا حد)
input bool   InpSoftStop     = true;   // الروبو كيسد الصفقة بنفسو فاش الخسارة توصل MaxLoss (بلا ستوب ديال السيرفر)
input double InpEmergencyUSD = 2.5;    // ستوب طوارئ بعيد فالسيرفر (حماية إلا طفى الكمبيوتر/الأنترنت). 0 = بلا ستوب نهائيا (خطير)
input bool   InpRunWinners   = true;   // خلي الصفقة الرابحة تكمل: ملي توصل InpTpUSD ما تتسدش، كتتبع القمة
input double InpGiveBackUSD  = 0.35;   // تسد ملي الربح يرجع هاد المبلغ من أعلى نقطة وصل ليها
input double InpMaxTpUSD     = 5.0;    // سقف الهدف فالسيرفر فوضع الجري (حماية)
input bool   InpCandleMode   = true;   // وضع الشموع: كل شمعة 15د كتسد، كندخل فاتجاهها (طالعة = شراء، نازلة = بيع)
input double InpCandleBodyATR= 0.3;    // أقل حجم للجسم (× ATR) باش تتحسب الشمعة
input bool   InpCandleScoreFilter = false; // ما ندخلش ضد Score (نقاط الهيكل). true = إشارات أقل وأحسن
input int    InpMinStopPts   = 20;     // أقل مسافة ستوب مقبولة (نقاط) فوق السبريد
input int    InpMinScore     = 3;      // أقل نقط للشراء (البوت: 3)
input int    InpSellExtra    = 1;      // نقطة زايدة للبيع
input double InpStopATR      = 2.5;    // الستوب = X ATR
input double InpT1           = 0.75;   // الأهداف بـ ATR
input double InpT2           = 1.0;
input double InpT3           = 1.5;
input double InpT4           = 2.0;
input double InpT5           = 2.5;
input int    InpCooldownMin  = 0;      // مدة الانتظار بين إشارتين
input int    InpMaxSpreadPts = 100;     // أقصى سبريد (نقاط)
input bool   InpUseDaily     = true;   // هيكل اليومي (+2/-2)
input long   InpMagic        = 770032;
input int    InpBars         = 1500;   // عدد شموع 15د للتحليل

#define PIVOT_N 3

CTrade trade;
datetime g_lastBar = 0;
datetime g_lastSignal = 0;

// --- بيانات
MqlRates R[];  double ATRv[];
MqlRates D[];
// --- pivots
int    pvI[]; double pvP[]; int pvK[];   // K: 1=H , -1=L

//+------------------------------------------------------------------+
void CalcATR(MqlRates &x[], int n, double &out[])
{
   ArrayResize(out, n);
   double tr[]; ArrayResize(tr, n);
   for(int i = 0; i < n; i++)
   {
      double t = x[i].high - x[i].low;
      if(i > 0)
      {
         t = MathMax(t, MathAbs(x[i].high - x[i-1].close));
         t = MathMax(t, MathAbs(x[i].low  - x[i-1].close));
      }
      tr[i] = t; out[i] = 0;
      if(i >= 13) { double s = 0; for(int k = i-13; k <= i; k++) s += tr[k]; out[i] = s / 14.0; }
   }
}

void CalcPivots(MqlRates &x[], int n, int &I[], double &P[], int &K[])
{
   ArrayResize(I, 0); ArrayResize(P, 0); ArrayResize(K, 0);
   for(int i = PIVOT_N; i < n - PIVOT_N; i++)
   {
      double hmax = -DBL_MAX, lmin = DBL_MAX;
      for(int j = i - PIVOT_N; j <= i + PIVOT_N; j++) { hmax = MathMax(hmax, x[j].high); lmin = MathMin(lmin, x[j].low); }
      if(x[i].high == hmax) { int s = ArraySize(I); ArrayResize(I, s+1); ArrayResize(P, s+1); ArrayResize(K, s+1); I[s] = i; P[s] = x[i].high; K[s] = 1; }
      if(x[i].low  == lmin) { int s = ArraySize(I); ArrayResize(I, s+1); ArrayResize(P, s+1); ArrayResize(K, s+1); I[s] = i; P[s] = x[i].low;  K[s] = -1; }
   }
}

// هيكل السوق: trend (+1/-1/0) و bos (+1/-1/0)
void MarketStructure(MqlRates &x[], int n, int &I[], double &P[], int &K[], int &trend, int &bos)
{
   trend = 0; bos = 0;
   int hi[3], lo[3]; int nh = 0, nl = 0;
   for(int k = ArraySize(I) - 1; k >= 0; k--)
   {
      if(K[k] == 1  && nh < 3) { hi[nh++] = k; }
      if(K[k] == -1 && nl < 3) { lo[nl++] = k; }
      if(nh >= 3 && nl >= 3) break;
   }
   // hi[0] = الأخيرة
   if(nh >= 2 && nl >= 2)
   {
      bool hh = P[hi[0]] > P[hi[1]], hl = P[lo[0]] > P[lo[1]];
      bool lh = P[hi[0]] < P[hi[1]], ll = P[lo[0]] < P[lo[1]];
      if(hh && hl) trend = 1; else if(lh && ll) trend = -1;
   }
   double close = x[n-1].close;
   if(nh >= 1 && close > P[hi[0]] && (n - 1 - I[hi[0]]) < 40) bos = 1;
   if(nl >= 1 && close < P[lo[0]] && (n - 1 - I[lo[0]]) < 40) bos = -1;
}

//+------------------------------------------------------------------+
// تقييم Score. كيرجع النقط، ويعبي side/atr/price
double Score(int &side, double &price, double &a)
{
   int n = ArraySize(R);
   price = R[n-1].close; a = ATRv[n-1]; side = 0;
   if(a <= 0) return 0;

   CalcPivots(R, n, pvI, pvP, pvK);
   int trend, bos; MarketStructure(R, n, pvI, pvP, pvK, trend, bos);

   int dtrend = 0;
   if(InpUseDaily && ArraySize(D) > 30)
   {
      int dI[]; double dP[]; int dK[]; int dbos;
      CalcPivots(D, ArraySize(D), dI, dP, dK);
      MarketStructure(D, ArraySize(D), dI, dP, dK, dtrend, dbos);
   }

   double score = 2.0 * dtrend + 1.0 * trend;
   if(bos != 0) score += bos;

   int np = ArraySize(pvI);

   // ---- Liquidity sweep (آخر 12 شمعة)
   int window = 12;
   for(int i = n - 1; i > n - 1 - window && i >= 0; i--)
   {
      double rng = MathMax(R[i].high - R[i].low, 1e-9);
      bool found = false;
      for(int k = np - 1; k >= 0 && !found; k--)
      {
         if(!(pvI[k] < i - PIVOT_N && pvI[k] > i - 60)) continue;
         double lv = pvP[k]; int dir = 0; double wick = 0;
         double a_i = ATRv[i];
         if(pvK[k] == 1 && R[i].high > lv + 0.05 * a_i && R[i].close < lv)
         { wick = (R[i].high - MathMax(R[i].open, R[i].close)) / rng; dir = -1; }
         else if(pvK[k] == -1 && R[i].low < lv - 0.05 * a_i && R[i].close > lv)
         { wick = (MathMin(R[i].open, R[i].close) - R[i].low) / rng; dir = 1; }
         else continue;
         int cnt = 0, after = n - 1 - i;
         for(int j = i + 1; j < n; j++) { if(dir == -1 && R[j].close > lv) cnt++; if(dir == 1 && R[j].close < lv) cnt++; }
         bool fake = (after >= 1 && cnt >= 2);
         bool real = false;
         if(!fake && wick >= 0.5 && (after == 0 || (dir == -1 && R[n-1].close < lv) || (dir == 1 && R[n-1].close > lv))) real = true;
         if(real) score += 2.0 * dir;
         found = true;
      }
      if(found) break;
   }

   // ---- FVG (آخر 60 شمعة، آخر 3 غير مغلقة)
   double fLo[], fHi[]; int fD[]; ArrayResize(fLo, 0); ArrayResize(fHi, 0); ArrayResize(fD, 0);
   for(int i = MathMax(2, n - 60); i < n; i++)
   {
      if(R[i].low > R[i-2].high && (R[i].low - R[i-2].high) > 0.2 * ATRv[i])
      {
         double zl = R[i-2].high, zh = R[i].low; bool closed = false;
         for(int j = i + 1; j < n; j++) if(R[j].close < zl) { closed = true; break; }
         if(!closed) { int s = ArraySize(fLo); ArrayResize(fLo, s+1); ArrayResize(fHi, s+1); ArrayResize(fD, s+1); fLo[s] = zl; fHi[s] = zh; fD[s] = 1; }
      }
      if(R[i].high < R[i-2].low && (R[i-2].low - R[i].high) > 0.2 * ATRv[i])
      {
         double zl = R[i].high, zh = R[i-2].low; bool closed = false;
         for(int j = i + 1; j < n; j++) if(R[j].close > zh) { closed = true; break; }
         if(!closed) { int s = ArraySize(fLo); ArrayResize(fLo, s+1); ArrayResize(fHi, s+1); ArrayResize(fD, s+1); fLo[s] = zl; fHi[s] = zh; fD[s] = -1; }
      }
   }
   int nf = ArraySize(fLo);
   for(int k = MathMax(0, nf - 3); k < nf; k++)
      if(fLo[k] - 0.3 * a <= price && price <= fHi[k] + 0.3 * a) { score += fD[k]; break; }

   // ---- Breakout مؤكد
   if(n > 22)
   {
      double mx = -DBL_MAX, mn = DBL_MAX;
      for(int j = n - 21; j <= n - 2; j++) { mx = MathMax(mx, R[j].high); mn = MathMin(mn, R[j].low); }
      bool strong = MathAbs(R[n-1].close - R[n-1].open) > 0.8 * a;
      if(price > mx && strong) score += 1;
      else if(price < mn && strong) score -= 1;
   }

   // ---- S/R: تجميع الـ pivots
   double lvl[]; ArrayResize(lvl, np);
   for(int k = 0; k < np; k++) lvl[k] = pvP[k];
   ArraySort(lvl);
   double zLo[], zHi[]; int zC[]; ArrayResize(zLo, 0); ArrayResize(zHi, 0); ArrayResize(zC, 0);
   double cLo = 0, cHi = 0; int cC = 0; double prev = 0;
   for(int k = 0; k < np; k++)
   {
      if(cC > 0 && lvl[k] - prev > 0.5 * a)
      {
         if(cC >= 2) { int s = ArraySize(zLo); ArrayResize(zLo, s+1); ArrayResize(zHi, s+1); ArrayResize(zC, s+1); zLo[s] = cLo; zHi[s] = cHi; zC[s] = cC; }
         cC = 0;
      }
      if(cC == 0) { cLo = lvl[k]; }
      cHi = lvl[k]; cC++; prev = lvl[k];
   }
   if(cC >= 2) { int s = ArraySize(zLo); ArrayResize(zLo, s+1); ArrayResize(zHi, s+1); ArrayResize(zC, s+1); zLo[s] = cLo; zHi[s] = cHi; zC[s] = cC; }
   int sup = -1, res = -1;
   for(int z = 0; z < ArraySize(zLo); z++)
   {
      if(zHi[z] <= price && (sup < 0 || zHi[z] > zHi[sup])) sup = z;
      if(zLo[z] >= price && (res < 0 || zLo[z] < zLo[res])) res = z;
   }
   if(sup >= 0 && price - zHi[sup] < 0.7 * a) score += 1;
   if(res >= 0 && zLo[res] - price < 0.7 * a) score -= 1;

   // ---- Fib 0.5-0.786
   int lh = -1, ll = -1;
   for(int k = np - 1; k >= 0 && (lh < 0 || ll < 0); k--) { if(pvK[k] == 1 && lh < 0) lh = k; if(pvK[k] == -1 && ll < 0) ll = k; }
   if(lh >= 0 && ll >= 0)
   {
      double zl, zh; int fd;
      if(pvI[lh] > pvI[ll]) { double lo = pvP[ll], hi = pvP[lh]; fd = 1;  zl = hi - 0.786 * (hi - lo); zh = hi - 0.5 * (hi - lo); }
      else                  { double lo = pvP[ll], hi = pvP[lh]; fd = -1; zl = lo + 0.5 * (hi - lo);   zh = lo + 0.786 * (hi - lo); }
      if(zl <= price && price <= zh) score += fd;
   }

   side = (score > 0) ? 1 : (score < 0 ? -1 : 0);
   return score;
}

//+------------------------------------------------------------------+
int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(30);
   if(Period() != PERIOD_M15) Print("⚠️ شغّل EA على فريم M15 (باش يطابق البوت)");
   return INIT_SUCCEEDED;
}

int CountOpen()
{
   int c = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk > 0 && PositionGetInteger(POSITION_MAGIC) == InpMagic && PositionGetString(POSITION_SYMBOL) == _Symbol) c++;
   }
   return c;
}

// ربح/خسارة اليوم المسدودة (من بداية يوم السيرفر)
double TodayPL()
{
   MqlDateTime d; TimeToStruct(TimeCurrent(), d); d.hour = 0; d.min = 0; d.sec = 0;
   datetime t0 = StructToTime(d);
   if(!HistorySelect(t0, TimeCurrent() + 60)) return 0;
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

// ستوب برمجي: كيسد الصفقة إلا الخسارة العائمة (مع السبريد) وصلات MaxLoss
void ManageSoftStop()
{
   if(!InpSoftStop || InpMaxLossUSD <= 0) return;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      double pl = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      if(pl <= -InpMaxLossUSD)
      {
         if(trade.PositionClose(tk)) PrintFormat("سد برمجي: خسارة %.2f$ (الحد %.2f$)", pl, InpMaxLossUSD);
         else PrintFormat("فشل السد البرمجي #%I64u خطأ %d", tk, GetLastError());
      }
   }
}

ulong  g_tk[20]; double g_peak[20]; int g_n = 0;
// جري الربح: ملي الربح يوصل InpTpUSD كنتبعو القمة، وكنسدو ملي يرجع InpGiveBackUSD
void ManageRunner()
{
   if(!InpRunWinners || InpTpUSD <= 0) return;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      double pl = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      int k = -1; for(int j = 0; j < g_n; j++) if(g_tk[j] == tk) { k = j; break; }
      if(k < 0)
      {
         if(pl < InpTpUSD) continue;                     // ما وصلش الهدف بعد
         if(g_n >= 20) g_n = 0;
         k = g_n++; g_tk[k] = tk; g_peak[k] = pl;
         PrintFormat("#%I64u وصل الهدف (%.2f$)، كنخليه يكمل", tk, pl);
      }
      if(pl > g_peak[k]) g_peak[k] = pl;
      if(pl <= g_peak[k] - InpGiveBackUSD)
      {
         if(trade.PositionClose(tk)) PrintFormat("سد الربح: %.2f$ (القمة %.2f$)", pl, g_peak[k]);
         g_tk[k] = 0;
      }
   }
}

void OnTick()
{
   ManageRunner();
   ManageSoftStop();                     // كل تيك
   datetime bt = iTime(_Symbol, PERIOD_M15, 0);
   if(bt == g_lastBar) return;
   g_lastBar = bt;                       // شمعة جديدة = اللي قبلها سدات
   if(CountOpen() >= InpMaxPositions) return;
   if(InpDailyLossUSD > 0 && TodayPL() <= -InpDailyLossUSD) { Print("وصلنا الحد اليومي للخسارة، توقف حتى الغد"); return; }
   if(g_lastSignal > 0 && TimeCurrent() - g_lastSignal < InpCooldownMin * 60) return;
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) return;

   ArraySetAsSeries(R, false); ArraySetAsSeries(D, false);
   int got = CopyRates(_Symbol, PERIOD_M15, 1, InpBars, R);     // من الشمعة 1 = غير المسدودة
   if(got < 300) return;
   if(InpUseDaily) CopyRates(_Symbol, PERIOD_D1, 1, 300, D);
   CalcATR(R, got, ATRv);

   int side; double price, a;
   double sc = Score(side, price, a);
   double need = InpMinScore + (sc < 0 ? InpSellExtra : 0);
   PrintFormat("Score=%.1f (يلزم %.0f) بار %s ATR=%.2f سبريد=%d", sc, need, TimeToString(R[got-1].time), a, (int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD));
   if(InpCandleMode)
   {
      double body = R[got-1].close - R[got-1].open;
      if(MathAbs(body) < InpCandleBodyATR * a) return;
      int cs = (body > 0) ? 1 : -1;
      if(InpCandleScoreFilter && ((cs == 1 && sc < 0) || (cs == -1 && sc > 0))) return;
      side = cs;
   }
   else if(side == 0 || MathAbs(sc) < need) return;

   double risk = InpStopATR * a;
   double tk[5] = {InpT1, InpT2, InpT3, InpT4, InpT5};
   int nt = MathMax(1, MathMin(5, InpTargets));
   double px = (side == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double tpDist = 0;
   if(InpMaxLossUSD > 0)
   {
      // خسارة الصفقة = لوت × (tickValue/tickSize) × المسافة => نحسب المسافة اللي كتعطي MaxLoss
      double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE), ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
      if(tv <= 0 || ts <= 0) return;
      risk = InpMaxLossUSD / (InpLot * (tv / ts));
      double minDist = InpMinStopPts * _Point;
      double spreadPx = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
      if(risk < minDist || risk <= spreadPx)
      {
         PrintFormat("ما دخلتش: ستوب %.2f$ صغير بزاف على السبريد %.2f$", risk, spreadPx);
         return;
      }
      nt = 1;
      if(InpTpUSD > 0) tpDist = (InpRunWinners ? MathMax(InpMaxTpUSD, InpTpUSD) : InpTpUSD) / (InpLot * (tv / ts));
   }
   double slDist = risk;
   if(InpMaxLossUSD > 0 && InpSoftStop)
   {
      double tv2 = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE), ts2 = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
      slDist = (InpEmergencyUSD > 0 && tv2 > 0 && ts2 > 0) ? InpEmergencyUSD / (InpLot * (tv2 / ts2)) : 0;   // 0 = بلا ستوب سيرفر
   }
   double sl = (slDist > 0) ? NormalizeDouble(px - side * slDist, _Digits) : 0;
   PrintFormat("Score %.1f -> %s @ %.2f SL %.2f (خطر %.2f) ATR %.2f", sc, side == 1 ? "BUY" : "SELL", px, sl, risk, a);
   bool any = false;
   for(int k = 0; k < nt; k++)
   {
      double tp = NormalizeDouble(px + side * (tpDist > 0 ? tpDist : tk[k] * a), _Digits);
      bool ok = (side == 1) ? trade.Buy(InpLot, _Symbol, 0, sl, tp, "ScoreMicro T" + IntegerToString(k+1))
                            : trade.Sell(InpLot, _Symbol, 0, sl, tp, "ScoreMicro T" + IntegerToString(k+1));
      if(ok) any = true; else PrintFormat("order T%d failed: %d", k+1, GetLastError());
   }
   if(any) g_lastSignal = TimeCurrent();
}
//+------------------------------------------------------------------+
