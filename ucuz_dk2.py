"""Ucuz güç 3+ / güç 2 — dakikaya göre +1 gol isabeti ve 1.08'in yetip yetmediği — SADECE OKUR.
Güç: aynı maç+skorda ilk Üst sinyalinden sonraki 40 sn içinde kaç farklı Üst çizgi (botla aynı). Maç sonu: skor tablosu (≥2 saat önce bitmiş).
'gereken oran' = vergi sonrası başa baş 1 + (1/p - 1)/0.88"""
import sqlite3, time
from collections import defaultdict
U = sqlite3.connect("file:/root/Volkano-Sinyal/data/ucuz_bot.db?mode=ro", uri=True)
son = {i: (g, t) for i, g, t in U.execute("SELECT iid, MAX(g1 + g2), MAX(t) FROM skor GROUP BY iid")}
now = time.time()
K = {}
for t, iid, dk, g1, g2, sn, r, dus in U.execute("SELECT t, iid, dk, g1, g2, sinyal, r, idd_dus FROM iz WHERE sinyal LIKE 'Üst%' ORDER BY t"):
    a = (iid, g1, g2)
    if a not in K:
        K[a] = {"t": t, "dk": dk or 0, "L": {sn}, "dus": (dus or 0) > 0, "dmin": r if r is not None else 9}
    elif t - K[a]["t"] <= 40:
        K[a]["L"].add(sn); K[a]["dus"] |= (dus or 0) > 0; K[a]["dmin"] = min(K[a]["dmin"], r if r is not None else 9)
def b(dk):
    for s_, e in ((0, 30), (30, 45), (45, 60), (60, 70), (70, 75), (75, 80), (80, 85), (85, 99)):
        if dk < e: return f"{s_:>2}-{e}"
G = defaultdict(lambda: [0, 0])
for (iid, g1, g2), x in K.items():
    if iid not in son or now - son[iid][1] < 7200: continue
    n = len(x["L"]); grup = ("güç 3+ düşüş var" if x["dus"] else "güç 3+ düşüş yok") if n >= 3 else "güç 2 düşüş var" if n == 2 and x["dus"] else "güç 2 düşüş yok" if n == 2 else None
    if not grup: continue
    tut = son[iid][0] - (g1 + g2) >= 1
    for k in ((grup, b(x["dk"])), (grup, "TÜMÜ")):
        G[k][0] += 1; G[k][1] += tut
print(f"{'grup':<18}{'dakika':<8}{'n':>5}{'+1 gol':>9}{'gereken oran':>14}{'1.08 ile':>10}")
for k in sorted(G, key=lambda z: (z[0], z[1] != "TÜMÜ", z[1])):
    n, w = G[k]; p = w / n
    ger = 1 + (1 / p - 1) / 0.88 if p else 99
    print(f"{k[0]:<18}{k[1]:<8}{n:>5}{100*p:>8.0f}%{ger:>14.2f}{('KÂR' if ger <= 1.08 else 'zarar'):>10}")
