"""Basket UCUZ ALT — seçicilik testi, GEÇMİŞ sinyallerle (gerçek bahis 16 tane, az). SADECE OKUR.
Botun kuralı gibi: Volkano'da sinyal baremi +3, gerçek (taze) oran ≥1.50, (maç, çeyrek) başına ilk sinyal. Vergi %12 kârdan.
Kırılım: duruş (mola <100 sn · arasi 100-300 · devre 300+), değer, çeyrek, oran ve duruş × değer."""
import json, sqlite3
from collections import defaultdict
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
R, gor = [], set()
for s in c.execute("SELECT * FROM sinyal WHERE tip='ucuz' AND taraf='Alt' AND pazar!=64 AND sonuc_t IS NOT NULL AND kesin IN (1,2) AND vk_taze IS NOT NULL ORDER BY t"):
    s = dict(s)
    dk = s["dk"] or ""
    q = dk[:2]
    if (s["iid"], q) in gor:
        continue
    v = json.loads(s["vk_taze"]).get("+3")
    if not isinstance(v, list) or v[1] < 1.50:
        continue
    gor.add((s["iid"], q))
    top = {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}[s["pazar"]]
    if top == v[0]:
        continue
    sn = int(dk.split("⏸")[1].replace("sn", "")) if "⏸" in dk else 60
    tut = top < v[0]
    R.append(dict(tut=tut, k=(v[1] - 1) * .88 if tut else -1, od=v[1], q=q, dv=s["deger"], pz=s["pazar"],
                  d="mola" if sn < 100 else "arasi" if sn < 300 else "devre"))
print(f"geçmiş sinyal (bot kuralıyla oynanabilir): {len(R)} · isabet {100*sum(r['tut'] for r in R)/max(1,len(R)):.0f}% · ROI {100*sum(r['k'] for r in R)/max(1,len(R)):+.0f}%")


def kir(ad, f):
    G = defaultdict(list)
    for r in R:
        G[f(r)].append(r)
    print(f"\n-- {ad} --")
    for g in sorted(G, key=str):
        X = G[g]
        print(f"  {str(g):<22} n {len(X):>4} · isabet {100*sum(x['tut'] for x in X)/len(X):>3.0f}% · ROI {100*sum(x['k'] for x in X)/len(X):>+4.0f}% · ort.oran {sum(x['od'] for x in X)/len(X):.2f}")


dvg = lambda r: "≤0.55" if r["dv"] <= .55 else "0.55-0.60" if r["dv"] <= .60 else "0.60-0.63" if r["dv"] <= .63 else "0.63-0.66"
kir("DURUŞ", lambda r: r["d"])
kir("DEĞER", dvg)
kir("ÇEYREK", lambda r: r["q"])
kir("PAZAR", lambda r: {140: "maç", 615: "ev", 616: "dep"}[r["pz"]])
kir("ORAN (+3)", lambda r: "1.50-1.55" if r["od"] < 1.55 else "1.55-1.70" if r["od"] < 1.70 else "1.70+")
kir("DURUŞ × DEĞER", lambda r: (r["d"], dvg(r)))
