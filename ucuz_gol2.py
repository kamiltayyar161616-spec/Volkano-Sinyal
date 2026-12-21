"""+1 GOL GELDİKTEN SONRA +2. GOL — SADECE OKUR.
Sinyal (Ucuz güç 3+/2, düşüş var/yok) -> 1. gol geldi mi, kaç dk sonra -> 1. golden sonra 2. gol geldi mi, kaç dk sonra.
'gereken oran': 1. gol anında 'bir gol daha' (yeni skor + 0.5 Üst) bahsinin vergili başa başı 1 + (1/p - 1)/0.88, 1. golün dakikasına göre."""
import sqlite3, statistics, time
from collections import defaultdict
U = sqlite3.connect("file:/root/Volkano-Sinyal/data/ucuz_bot.db?mode=ro", uri=True)
SK = defaultdict(list)
for iid, t, g1, g2 in U.execute("SELECT iid, t, g1, g2 FROM skor ORDER BY t"):
    SK[iid].append((t, g1 + g2))
now = time.time()
K = {}
for t, iid, dk, g1, g2, sn, dus in U.execute("SELECT t, iid, dk, g1, g2, sinyal, idd_dus FROM iz WHERE sinyal LIKE 'Üst%' ORDER BY t"):
    a = (iid, g1, g2)
    if a not in K:
        K[a] = {"t": t, "dk": dk or 0, "L": {sn}, "dus": (dus or 0) > 0}
    elif t - K[a]["t"] <= 40:
        K[a]["L"].add(sn); K[a]["dus"] |= (dus or 0) > 0
G = defaultdict(list)
for (iid, g1, g2), x in K.items():
    S = SK.get(iid)
    if not S or now - S[-1][0] < 7200: continue
    n = len(x["L"])
    if n < 2: continue
    grup = f"güç {'3+' if n >= 3 else 2} {'düşüş var' if x['dus'] else 'düşüş yok'}"
    g = g1 + g2
    t1 = next((t for t, tg in S if t >= x["t"] and tg >= g + 1), None)
    t2 = next((t for t, tg in S if t >= x["t"] and tg >= g + 2), None)
    son = S[-1][1]
    d1 = x["dk"] + (t1 - x["t"]) / 60 if t1 else None
    G[grup].append(dict(g1=t1 is not None, g2=son >= g + 2, d1=d1, s1=(t1 - x["t"]) / 60 if t1 else None, s12=(t2 - t1) / 60 if t1 and t2 else None))
def ger(p): return 1 + (1 / p - 1) / 0.88 if p else 99
for grup in sorted(G):
    L = G[grup]; n = len(L); B = [r for r in L if r["g1"]]
    print(f"\n=== {grup} · sinyal {n} ===")
    print(f"  +1 gol: %{100*len(B)/n:.0f}  · sinyalden 1. gole ortanca {statistics.median([r['s1'] for r in B]):.0f} dk" if B else "  +1 yok")
    if not B: continue
    C = [r for r in B if r["g2"]]
    print(f"  1. gol geldikten sonra 2. gol: %{100*len(C)/len(B):.0f} ({len(C)}/{len(B)}) · 1. golden 2. gole ortanca {statistics.median([r['s12'] for r in C if r['s12'] is not None]) if C else 0:.0f} dk")
    for ad, f in (("1. gol <45'", lambda r: r["d1"] < 45), ("1. gol 45-60'", lambda r: 45 <= r["d1"] < 60), ("1. gol 60-75'", lambda r: 60 <= r["d1"] < 75), ("1. gol 75'+", lambda r: r["d1"] >= 75)):
        X = [r for r in B if f(r)]
        if not X: continue
        p = sum(r["g2"] for r in X) / len(X)
        on = sum(1 for r in X if r["s12"] is not None and r["s12"] <= 10) / len(X)
        print(f"    {ad:<14} n {len(X):>3} · 2. gol %{100*p:>3.0f} (10 dk içinde %{100*on:.0f}) · 1. gol anında 'bir gol daha' için gereken oran {ger(p):.2f}")
