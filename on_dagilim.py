"""Basket MAÇ ÖNÜ değer dağılımı — SADECE OKUR (on_kayit). Eşik seçmek için: iddaa maç önü Alt/Üst değeri (iddaa oranı × Volkano adil ihtimali)
her maç+pazar+taraf için EN DÜŞÜK değer ve son kayıttaki (maça en yakın) değer; hangi eşikte kaç maç sinyal verirdi, sonuçlananların isabeti."""
import json, sqlite3, statistics, sys
from collections import defaultdict
sys.path.insert(0, "/root/Volkano-Sinyal"); import basket_bot as B
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True)
son = {i: (se, sd) for i, se, sd in c.execute("SELECT iid, se, sd FROM olay WHERE bitti=1")}
EN = {}
n_kayit = 0
for iid, t, ko, idd, vk in c.execute("SELECT iid, t, ko, idd, vk FROM on_kayit ORDER BY t"):
    n_kayit += 1
    P = json.loads(idd); VKM = {k: {float(L): tuple(x) for L, x in z.items()} for k, z in json.loads(vk).items()}
    for st, L_ in P.items():
        st = int(st); k = {114: "t", 619: "1", 620: "2"}[st]; mer = VKM.get(k)
        for L, a, u in L_:
            pu = B.p_ust(mer, L)
            if pu is None: continue
            for taraf, dv in (("Alt", a * (1 - pu)), ("Üst", u * pu)):
                key = (iid, st, taraf)
                e = EN.setdefault(key, {"min": 9, "son": None, "L_min": None, "ko": ko})
                if dv < e["min"]: e["min"], e["L_min"] = dv, L
                e["son"] = (dv, L, ko - t)
print(f"maç önü kayıt {n_kayit} · maç×pazar×taraf {len(EN)} · maç {len({k[0] for k in EN})}")
V = sorted(e["min"] for e in EN.values())
if V:
    print("en düşük değer dağılımı: %5/%10/%25/ortanca:", [round(V[int(len(V) * q)], 3) for q in (.05, .10, .25, .5)])
print(f"\n{'eşik':<7}{'en düşük ≤ eşik':>17}{'sonuçlu':>9}{'isabet':>8}   (maç başlamadan herhangi bir anda)")
for es in (0.66, 0.70, 0.72, 0.75, 0.78, 0.80):
    X = [(k, e) for k, e in EN.items() if e["min"] <= es]
    R = []
    for (iid, st, taraf), e in X:
        if iid not in son: continue
        se, sd = son[iid]; top = {114: se + sd, 619: se, 620: sd}[st]; L = e["L_min"]
        if top != L: R.append(top > L if taraf == "Üst" else top < L)
    print(f"≤{es:<6}{len(X):>17}{len(R):>9}{(f'%{100*sum(R)/len(R):.0f}' if R else '-'):>8}")
Y = [e["son"] for e in EN.values() if e["son"] and e["son"][2] <= 1800]
if Y:
    print(f"\nmaça ≤30 dk kala son değerler ({len(Y)}): en düşük 10 ->", sorted(round(y[0], 3) for y in Y)[:10])
