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
    for r in R:
        if k(r) is not None: G[k(r)].append(r)
    print(f"\n== {b} ==\n{'grup':<26}{'n':>4}{'isabet':>8}{'ROI':>7}{'ort VK':>8}")
    for g in sorted(G, key=str):
        L = G[g]; print(f"{str(g):<26}{len(L):>4}{100*sum(x['tut'] for x in L)/len(L):>7.0f}%{100*sum(x['roi'] for x in L)/len(L):>6.0f}%{sum(x['vo'] for x in L)/len(L):>8.2f}")
tablo("TÜMÜ", lambda r: "tümü")
tablo("PAZAR × TARAF", lambda r: (r["pz"], r["taraf"]))
tablo("DEĞER", lambda r: "≤0.75" if r["dv"] <= .75 else "0.75-0.76" if r["dv"] <= .76 else "0.76-0.77")
tablo("MAÇA KALAN SÜRE (sinyal ilk göründüğünde)", lambda r: "a <30 dk" if r["sa"] < .5 else "b 30-90 dk" if r["sa"] < 1.5 else "c 1.5-6 sa" if r["sa"] < 6 else "d 6-12 sa" if r["sa"] < 12 else "e 12+ sa")
tablo("MAÇA YAKIN (<90 dk) · PAZAR × TARAF", lambda r: (r["pz"], r["taraf"]) if r["sa"] < 1.5 else None)
tablo("VOLKANO ORANI", lambda r: "<1.75" if r["vo"] < 1.75 else "1.75-2.0" if r["vo"] < 2 else "2.0+")

# KAPANIŞ: her maçın başlamadan önceki SON kaydında (≤15 dk kala) değer ≤0.66 olan çizgiler — "maç başlarken ucuz" olan
import json
K = {}
for iid, t, ko, idd, vk in c.execute("SELECT iid, t, ko, idd, vk FROM on_kayit WHERE ko - t <= 900 AND ko > t ORDER BY t"):
    K[iid] = (idd, vk)
sys_ = __import__("sys"); sys_.path.insert(0, "/root/Volkano-Sinyal"); import basket_bot as B
KR = []
for iid, (idd, vk) in K.items():
    if iid not in son: continue
    se, sd = son[iid]; P, VKM = json.loads(idd), {k: {float(L): tuple(x) for L, x in z.items()} for k, z in json.loads(vk).items()}
    for st, L_ in P.items():
        st = int(st); k = {114: "t", 619: "1", 620: "2"}[st]; mer = VKM.get(k)
        for L, a, u in L_:
            pu = B.p_ust(mer, L)
            if pu is None: continue
            top = {114: se + sd, 619: se, 620: sd}[st]
            for taraf, od, dv in (("Alt", a, a * (1 - pu)), ("Üst", u, u * pu)):
                vo = (mer.get(L) or (None, None))[0 if taraf == "Alt" else 1]
                if dv > 0.77 or not vo or top == L: continue
                tut = top > L if taraf == "Üst" else top < L
                KR.append(dict(tut=tut, roi=(vo - 1) * 0.88 if tut else -1, vo=vo, dv=dv, pz={114: "maç", 619: "ev", 620: "dep"}[st], taraf=taraf, sa=0))
R = KR
print("\n######## KAPANIŞ (başlamadan ≤15 dk önceki son kayıtta ucuz olanlar) ########")
tablo("KAPANIŞ · TÜMÜ", lambda r: "tümü")
tablo("KAPANIŞ · PAZAR × TARAF", lambda r: (r["pz"], r["taraf"]))
tablo("KAPANIŞ · DEĞER", lambda r: "≤0.75" if r["dv"] <= .75 else "0.75-0.76" if r["dv"] <= .76 else "0.76-0.77")
