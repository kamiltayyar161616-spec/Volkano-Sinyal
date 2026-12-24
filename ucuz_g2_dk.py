"""Ucuz güç 2 / 3+ sinyallerinde, sinyal DAKİKASINA göre '1 gol daha' ve '2 gol daha' isabeti — SADECE OKUR.
Soru (24.12): İddaa Sinyal'deki gibi dk<31'de '2 gol daha' (Üst skor+1.5) yedeği Ucuz'a da eklenir mi? (iddaa sinyalde %88, alt oran 1.36)
Maç sonu toplam = skor tablosundaki EN YÜKSEK toplam (son satır bazen 0-0'a dönüyor). Gereken oran vergili (12%)."""
import sqlite3, time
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
    if not S or now - S[-1][0] < 7200 or len(x["L"]) < 2:
        continue
    son = max(tg for _, tg in S)
    g = g1 + g2
    if son < g:
        continue
    guc = "güç 3+" if len(x["L"]) >= 3 else "güç 2"
    d = x["dk"]
    b = "a <31" if d < 31 else "b 31-45" if d < 46 else "c 46-60" if d < 61 else "d 61-75" if d < 76 else "e 76+"
    for k in ((guc, "düşüş var" if x["dus"] else "düşüş yok", b), (guc, "hepsi", b)):
        G[k].append((son >= g + 1, son >= g + 2))
ger = lambda p, roi=0: 1 + ((1 + roi) / p - 1) / 0.88 if p else 99
print(f"{'grup':<34}{'n':>5}{'+1 gol':>8}{'+2 gol':>8}{'+2 başabaş':>11}{'+2 %10 kâr':>11}")
for k in sorted(G):
    L = G[k]
    if len(L) < 8:
        continue
    p1 = sum(a for a, _ in L) / len(L); p2 = sum(b for _, b in L) / len(L)
    print(f"{' · '.join(k):<34}{len(L):>5}{100*p1:>7.0f}%{100*p2:>7.0f}%{ger(p2):>11.2f}{ger(p2, .10):>11.2f}")
