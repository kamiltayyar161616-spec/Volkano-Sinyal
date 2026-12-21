"""Basket UCUZ ALT — Volkano'da sinyal baremi mi, birkaç sayı YUKARI barem mi? (kullanıcı: 'garanti olsun diye birkaç sayı üstüne Alt')
SADECE OKUR. Gerçek (taze) Volkano oranları: sinyal çizgisi ve ±1/±2 (Alt için +1/+2 = daha yüksek barem = daha kolay, oran düşük).
Her (maç, pazar, çeyrek) için ilk sinyal. ROI vergi %12 kârdan."""
import json, sqlite3
from collections import defaultdict
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
G, gor = defaultdict(list), set()
for s in c.execute("SELECT * FROM sinyal WHERE tip='ucuz' AND sonuc_t IS NOT NULL AND kesin IN (1,2) AND vk_taze IS NOT NULL ORDER BY t"):
    s = dict(s)
    a = (s["iid"], s["pazar"], s["taraf"], (s["dk"] or "")[:2])
    if a in gor or s["pazar"] == 64: continue
    gor.add(a)
    top = {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}.get(s["pazar"] or 140)
    z = json.loads(s["vk_taze"])
    for k, v in z.items():
        if k == "t" or not isinstance(v, list): continue
        L, od = v
        if top == L: continue
        tut = top > L if s["taraf"] == "Üst" else top < L
        q = (s["dk"] or "?")[:2]
        if s["taraf"] == "Alt":
            G[("Alt " + ("Ç1-2" if q in ("Ç1", "Ç2") else "Ç3-4"), k)].append((tut, (od - 1) * .88 if tut else -1, od))
            G[("Alt " + q, k)].append((tut, (od - 1) * .88 if tut else -1, od))
        else:
            G[(s["taraf"], k)].append((tut, (od - 1) * .88 if tut else -1, od))
print(f"{'grup':<11}{'barem':<7}{'n':>4}{'isabet':>8}{'ROI':>7}{'ort.oran':>9}   (Alt: +1/+2 = daha yüksek barem, daha güvenli)")
for k in sorted(G, key=lambda x: (x[0], int(x[1]) if x[1] != "+0" else 0)):
    if k[0] == "Üst": continue
    L = G[k]
    print(f"{k[0]:<11}{k[1]:<7}{len(L):>4}{100*sum(x[0] for x in L)/len(L):>7.0f}%{100*sum(x[1] for x in L)/len(L):>6.0f}%{sum(x[2] for x in L)/len(L):>9.2f}")
