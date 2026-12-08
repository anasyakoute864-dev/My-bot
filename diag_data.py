import os
os.environ.update({"ENTRY_TF": "15m", "MIN_SCORE": "3", "SIGNAL_STYLE": "scalp", "SCALP_STOP_ATR": "2.5", "SCALP_TARGETS": "0.75,1,1.5,2,2.5", "SCALP_STOP_MODE": "struct", "SCALP_TARGETS_R": "0.25,0.5,1,1.5,2", "SCALP_TP1_MIN": "2", "TRADE_HOURS_ET": "off"})
import gold_analyzer as ga, io, contextlib
print("T mode", ga.SCALP_STOP_MODE, ga.STYLE, ga.ENTRY_TF)
n = 0
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rs = ga.analyze_recent(200)
print("T bars", len(rs))
for res in rs:
    if res and res.get("decision") == "trade":
        n += 1
        print(f"T side={res['side']} entry={res['entry']:.1f} sl={res['sl']:.1f} risk={res['risk']:.1f} tps={[round(t,1) for t in res['targets']]}")
print("T done trades", n)
