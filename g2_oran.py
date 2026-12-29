"""29.12 kullanıcı: strateji +1.5 Üst (sinyal skoru + 2 gol). SADECE OKUR.
iddaa sinyal: data/iddaa_sinyal.db s (tip='ana') · Ucuz A/Ü: data/ucuz_bot.db iz (aynı maç+skor sinyal sayısı = güç).
Her grup × dakika bandı: sinyalden sonra +1 gol, +2 gol oranı ve +1.5 Üst için %12 vergiden sonra %10 kâr bırakan EN DÜŞÜK oran = 1 + (1.10/p − 1)/0.88."""
import sqlite3, sys
from collections import defaultdict
sys.path.insert(0, "/root/Volkano-Sinyal")
K = "/root/Volkano-Sinyal/data/"
G = defaultdict(list)
bant = lambda dk: "0-30" if dk < 31 else "31-45" if dk < 46 else "46-60" if dk < 61 else "61-75" if dk < 76 else "76+"
s = sqlite3.connect(f"file:{K}iddaa_sinyal.db?mode=ro", uri=True)
for dk, g1, g2, h, a in s.execute("SELECT dk, g1, g2, h, a FROM s WHERE tip='ana' AND h IS NOT NULL"):
    G[("iddaa sinyal", bant(dk or 0))].append(h + a - g1 - g2)
u = sqlite3.connect(f"file:{K}ucuz_bot.db?mode=ro", uri=True)
M = defaultdict(list)
for t, iid, dk, g1, g2, h, a in u.execute("SELECT t, iid, dk, g1, g2, h, a FROM iz WHERE h IS NOT NULL"):
    M[(iid, g1, g2)].append((t, dk or 0, h, a))
for (iid, g1, g2), X in M.items():
    X.sort(); t0, dk, h, a = X[0]
    n = sum(1 for x in X if x[0] - t0 <= 120)
    G[(f"ucuz güç {min(n, 3)}{'+' if n >= 3 else ''}", bant(dk))].append(h + a - g1 - g2)
print(f"{'grup':16} {'dk':6} {'n':>5} {'+1 gol':>7} {'+2 gol':>7}  +1.5 Üst alt oran (%10 kâr, vergili)")
for (g, b), F in sorted(G.items()):
    if len(F) < 15:
        continue
    p1 = sum(f >= 1 for f in F) / len(F); p2 = sum(f >= 2 for f in F) / len(F)
    alt = f"{1 + (1.10 / p2 - 1) / 0.88:.2f}" if p2 else "-"
    print(f"{g:16} {b:6} {len(F):5} {100*p1:6.0f}% {100*p2:6.0f}%  {alt}")
