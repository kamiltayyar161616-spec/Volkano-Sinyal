"""Basket UCUZ ALT — TEMPO filtresi testi (22.12 kullanıcı, Samsung 162.5 Alt -> 195). SADECE OKUR.
Tempo = biten periyotların (çeyrek / NCAA devre) ortalama sayısı × periyot sayısı. Bahis baremi (Volkano, sinyal +3) ile oranı.
Periyot sonu skoru: an tablosunda bir sonraki periyot etiketli ilk kayıt (yoksa periyodun son kaydı). Sadece maç toplamı (140).
Bot kuralı: +3 barem, gerçek (taze) Volkano oranı ≥1.50, (maç, periyot) başına ilk sinyal. Vergi %12 kârdan."""
import json, sqlite3
from collections import defaultdict
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True); c.row_factory = sqlite3.Row


def per(dk):
    return int(dk[1]) if dk and dk.startswith("Ç") and dk[1:2].isdigit() else None


AN = defaultdict(list)
for r in c.execute("SELECT iid, t, se, sd, dk FROM an ORDER BY iid, t"):
    p = per(r["dk"])
    if p:
        AN[r["iid"]].append((r["t"], p, r["se"] + r["sd"]))


def sonlar(iid):
    L = AN.get(iid, [])
    mx = max((p for _, p, _ in L), default=0)
    S = {}
    for k in range(1, 5):
        nxt = [tp for _, p, tp in L if p == k + 1]
        cur = [tp for _, p, tp in L if p == k]
        if nxt:
            S[k] = min(nxt)
        elif cur and mx > k:
            S[k] = max(cur)
    return S, mx


R, gor = [], set()
for s in c.execute("SELECT * FROM sinyal WHERE tip='ucuz' AND taraf='Alt' AND pazar=140 AND sonuc_t IS NOT NULL AND kesin IN (1,2) AND vk_taze IS NOT NULL ORDER BY t"):
    s = dict(s)
    q = per(s["dk"])
    if not q or (s["iid"], q) in gor:
        continue
    v = json.loads(s["vk_taze"]).get("+3")
    if not isinstance(v, list) or v[1] < 1.50:
        continue
    gor.add((s["iid"], q))
    top = s["son_se"] + s["son_sd"]
    if top == v[0]:
        continue
    S, mx = sonlar(s["iid"])
    np_ = 4 if mx >= 3 else 2
    bit = [k for k in range(1, q) if k in S]
    tempo = None
    if bit and len(bit) == q - 1:
        tempo = S[q - 1] / (q - 1) * np_
    tut = top < v[0]
    R.append(dict(tut=tut, k=(v[1] - 1) * .88 if tut else -1, od=v[1], q=q, oran=None if tempo is None else tempo / v[0], tempo=tempo, L=v[0], fark=v[0] - top))
print(f"maç toplamı ucuz Alt (bot kuralı): {len(R)} · isabet {100*sum(r['tut'] for r in R)/max(1,len(R)):.0f}% · ROI {100*sum(r['k'] for r in R)/max(1,len(R)):+.0f}%")


def kir(ad, f, X=R):
    G = defaultdict(list)
    for r in X:
        G[f(r)].append(r)
    print(f"\n-- {ad} --")
    for g in sorted(G, key=str):
        Y = G[g]
        print(f"  {str(g):<26} n {len(Y):>4} · isabet {100*sum(x['tut'] for x in Y)/len(Y):>3.0f}% · ROI {100*sum(x['k'] for x in Y)/len(Y):>+4.0f}%")


kir("TEMPO / BAHİS BAREMİ", lambda r: "Ç1 (biten periyot yok)" if r["oran"] is None else "a <0.95 (yavaş)" if r["oran"] < .95 else "b 0.95-1.00" if r["oran"] < 1 else "c 1.00-1.05" if r["oran"] < 1.05 else "d 1.05+ (hızlı)")
T = [r for r in R if r["oran"] is not None]
for e in (0.97, 1.00, 1.03):
    a = [r for r in T if r["oran"] < e]
    if a:
        print(f"  filtre: tempo < barem×{e:.2f} olanları oyna -> n {len(a)} · isabet {100*sum(x['tut'] for x in a)/len(a):.0f}% · ROI {100*sum(x['k'] for x in a)/len(a):+.0f}%  (elenen {len(T)-len(a)})")
print("\nÇ2+ sinyaller tek tek (tempo, barem, son, sonuç):")
for r in T:
    print(f"  Ç{r['q']} tempo {r['tempo']:.0f} · barem {r['L']} · oran {r['oran']:.2f} · fark {r['fark']:+.0f} · {'✅' if r['tut'] else '❌'}")
