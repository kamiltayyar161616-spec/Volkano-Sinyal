"""İddaa Sinyal (tip='ana') — dakikaya göre +1 gol / +2 gol isabeti — SADECE OKUR.
Maç sonu skoru: ucuz_bot.db skor tablosu (her iddaa canlı maçının son görülen skoru). Biten maç: son skor kaydı ≥ 2 saat önce.
'gereken oran' = vergi (%12 kârdan) sonrası başa baş: 1 + (1/p - 1)/0.88"""
import sqlite3, time
from collections import defaultdict
I = sqlite3.connect("file:/root/Volkano-Sinyal/data/iddaa_sinyal.db?mode=ro", uri=True)
U = sqlite3.connect("file:/root/Volkano-Sinyal/data/ucuz_bot.db?mode=ro", uri=True)
son = {i: (g, t) for i, g, t in U.execute("SELECT iid, MAX(g1 + g2), MAX(t) FROM skor GROUP BY iid")}
now = time.time()
G, gor = defaultdict(lambda: [0, 0, 0]), set()
for key, dk, g1, g2 in I.execute("SELECT key, dk, g1, g2 FROM s WHERE tip='ana' AND dk IS NOT NULL"):
    try:
        iid = int(str(key).split("|")[0])
    except ValueError:
        continue
    if (iid, g1, g2) in gor or iid not in son or now - son[iid][1] < 7200:
        continue
    gor.add((iid, g1, g2))
    f = son[iid][0] - (g1 + g2)
    b = "a <31" if dk < 31 else "b 31-45" if dk < 45 else "c 45-50" if dk < 50 else "d 50-65" if dk < 65 else "e 65-75" if dk < 75 else "f 75+"
    for k in (b, "TÜMÜ"):
        G[k][0] += 1; G[k][1] += f >= 1; G[k][2] += f >= 2
print(f"{'dakika':<10}{'n':>5}{'+1 gol':>9}{'gereken oran':>14}{'+2 gol':>9}{'gereken':>9}")
for k in sorted(G):
    n, a, b = G[k]
    p1, p2 = a / n, b / n
    g1_ = 1 + (1 / p1 - 1) / 0.88 if p1 else 0; g2_ = 1 + (1 / p2 - 1) / 0.88 if p2 else 0
    print(f"{k:<10}{n:>5}{100*p1:>8.0f}%{g1_:>14.2f}{100*p2:>8.0f}%{g2_:>9.2f}")
