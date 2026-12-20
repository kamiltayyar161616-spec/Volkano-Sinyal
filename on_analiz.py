"""Basket MAÇ ÖNÜ ucuz sinyalleri — SADECE OKUR. Sonuç: maç canlıda izlendiyse olay tablosunun maç sonu skoru (Goaloo teyitli ya da son görülen).
ROI: sinyal anındaki Volkano TAZE oranı (aynı barem, aynı taraf), vergi %12 kârdan. Her (maç, pazar, taraf) için İLK sinyal."""
import sqlite3
from collections import defaultdict
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True)
son = {i: (se, sd) for i, se, sd in c.execute("SELECT iid, se, sd FROM olay WHERE bitti=1")}
R, gor = [], set()
for iid, t, ko, mac, pz, taraf, L, od, dv, vo in c.execute("SELECT iid, t, ko, mac, pazar, taraf, cizgi, oran, deger, vk_oran FROM on_sinyal ORDER BY t"):
    a = (iid, pz, taraf)
    if a in gor: continue
    gor.add(a)
    if iid not in son or not vo: continue
    se, sd = son[iid]; top = {114: se + sd, 619: se, 620: sd}[pz]
    if top == L: continue
    tut = top > L if taraf == "Üst" else top < L
    R.append(dict(tut=tut, roi=(vo - 1) * 0.88 if tut else -1, vo=vo, dv=dv, pz={114: "maç", 619: "ev", 620: "dep"}[pz], taraf=taraf, sa=(ko - t) / 3600))
toplam = c.execute("SELECT COUNT(*), COUNT(DISTINCT iid) FROM on_sinyal").fetchone()
print(f"maç önü sinyal {toplam[0]} · maç {toplam[1]} · sonuçlanan (tekil) {len(R)}")
def tablo(b, k):
    G = defaultdict(list)
    for r in R: G[k(r)].append(r)
    print(f"\n== {b} ==\n{'grup':<26}{'n':>4}{'isabet':>8}{'ROI':>7}{'ort VK':>8}")
    for g in sorted(G, key=str):
        L = G[g]; print(f"{str(g):<26}{len(L):>4}{100*sum(x['tut'] for x in L)/len(L):>7.0f}%{100*sum(x['roi'] for x in L)/len(L):>6.0f}%{sum(x['vo'] for x in L)/len(L):>8.2f}")
tablo("TÜMÜ", lambda r: "tümü")
tablo("PAZAR × TARAF", lambda r: (r["pz"], r["taraf"]))
tablo("DEĞER", lambda r: "≤0.55" if r["dv"] <= .55 else "0.55-0.60" if r["dv"] <= .60 else "0.60-0.66")
tablo("MAÇA KALAN SÜRE", lambda r: "<2 sa" if r["sa"] < 2 else "2-6 sa" if r["sa"] < 6 else "6-12 sa" if r["sa"] < 12 else "12+ sa")
tablo("VOLKANO ORANI", lambda r: "<1.75" if r["vo"] < 1.75 else "1.75-2.0" if r["vo"] < 2 else "2.0+")
