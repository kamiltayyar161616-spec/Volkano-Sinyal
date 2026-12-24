"""Basket UCUZ ALT — barem kaydırma +0..+6 × duruş, gerçek (taze) Volkano oranıyla. SADECE OKUR.
(maç, çeyrek) başına ilk sinyal. Sütun: ROI% (n) · alt satır isabet. 'oran≥1.50' satırı = botun alabileceği.
Kullanım: python3 basket_barem3.py [GG.AA başlangıç]"""
import json, sqlite3, sys, time
from collections import defaultdict
from datetime import datetime
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
t0 = 0
if len(sys.argv) > 1:
    g, a = sys.argv[1].split(".")
    t0 = int(datetime(2026, int(a), int(g)).timestamp()) - 3 * 3600
G, gor = defaultdict(list), set()
for s in c.execute("SELECT * FROM sinyal WHERE tip='ucuz' AND taraf='Alt' AND pazar!=64 AND sonuc_t IS NOT NULL AND kesin IN (1,2) AND vk_taze IS NOT NULL AND t>=? ORDER BY t", (t0,)):
    s = dict(s)
    dk = s["dk"] or ""
    if (s["iid"], dk[:2]) in gor:
        continue
    gor.add((s["iid"], dk[:2]))
    sn = int(dk.split("⏸")[1].replace("sn", "")) if "⏸" in dk else 60
    d = "mola" if sn < 100 else "arasi" if sn < 300 else "devre"
    top = {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}[s["pazar"]]
    z = json.loads(s["vk_taze"])
    for k in range(0, 7):
        v = z.get(f"+{k}")
        if not isinstance(v, list) or top == v[0]:
            continue
        tut = top < v[0]
        r = (tut, (v[1] - 1) * .88 if tut else -1)
        for grp in (d, "TÜMÜ"):
            G[(grp, k, "hepsi")].append(r)
            if v[1] >= 1.50:
                G[(grp, k, "≥1.50")].append(r)
print(f"sinyal (maç,çeyrek tekil): {len(gor)}" + (f" · {sys.argv[1]}'den beri" if t0 else ""))
for grp in ("TÜMÜ", "mola", "devre", "arasi"):
    for f in ("hepsi", "≥1.50"):
        s1 = f"{grp:<6}{f:<6}"
        s2 = " " * 12
        for k in range(7):
            X = G.get((grp, k, f), [])
            s1 += f"{(f'{100*sum(x[1] for x in X)/len(X):+.0f}({len(X)})') if X else '-':>10}"
            s2 += f"{(f'{100*sum(x[0] for x in X)/len(X):.0f}%') if X else '-':>10}"
        print(s1); print(s2)
    print()
print("sütunlar: +0 +1 +2 +3 +4 +5 +6 (Volkano baremi sinyal baremi üstü) · üst satır ROI(n), alt satır isabet")
