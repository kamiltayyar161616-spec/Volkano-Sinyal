"""Basket MAÇ ÖNÜ — GENİŞ analiz (22.12 kullanıcı). SADECE OKUR, on_kayit tablosundan (bot her taramada iddaa + Volkano baremlerinin tamamını kaydediyor).
Maça 3 sa – 5 dk kala, her maç ve zaman dilimi için o dilimdeki SON kayıt. iddaa'nın her baremi, her taraf: değer = iddaa oranı × Volkano adil ihtimali (0.15–1.25).
Oynanan: Volkano'da aynı taraf, barem d = -3..+3 kaydırılmış (Alt için +d daha kolay, Üst için -d daha kolay). ROI vergi %12 kârdan.
Kullanım: python3 on_genis.py [maç|ev|dep]"""
import json, sqlite3, sys
from collections import defaultdict
sys.path.insert(0, "/root/Volkano-Sinyal")
import basket_bot as B
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True)
son = {i: (se, sd) for i, se, sd in c.execute("SELECT iid, se, sd FROM olay WHERE bitti=1")}
teyitli = {i for (i,) in c.execute("SELECT DISTINCT iid FROM sinyal WHERE kesin=1")} | {i for (i,) in c.execute("SELECT DISTINCT iid FROM aday WHERE kesin=1")}
PZ = {"114": "maç", "619": "ev", "620": "dep"}
FILTRE = sys.argv[1] if len(sys.argv) > 1 else None


def dilim(s):
    return "a 3-1.5 sa" if s > 5400 else "b 90-30 dk" if s > 1800 else "c 30-5 dk"


SON = {}
for iid, t, ko, idd, vk in c.execute("SELECT iid, t, ko, idd, vk FROM on_kayit WHERE ko - t BETWEEN 300 AND 10800 ORDER BY t"):
    SON[(iid, dilim(ko - t))] = (idd, vk)
DV = [(0.15, 0.70), (0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.00), (1.00, 1.25)]
D = (-3, -2, -1, 0, 1, 2, 3)
G = defaultdict(list)          # (taraf, değer aralığı, d) -> [(tut, roi)]
Z = defaultdict(list)          # (zaman dilimi, taraf, değer aralığı) -> d=0
mac_n = set()
for (iid, dl), (idd, vk) in SON.items():
    if iid not in son:
        continue
    se, sd = son[iid]
    P = json.loads(idd)
    VKM = {k: {float(L): tuple(x) for L, x in z.items()} for k, z in json.loads(vk).items()}
    for st, L_ in P.items():
        if FILTRE and PZ.get(st) != FILTRE:
            continue
        k = {"114": "t", "619": "1", "620": "2"}[st]
        mer = VKM.get(k)
        top = {"114": se + sd, "619": se, "620": sd}[st]
        for L, a, u in L_:
            pu = B.p_ust(mer, L)
            if pu is None:
                continue
            for taraf, od, dv in (("Alt", a, a * (1 - pu)), ("Üst", u, u * pu)):
                ar = next((x for x in DV if x[0] <= dv < x[1]), None)
                if not ar:
                    continue
                mac_n.add(iid)
                i = 0 if taraf == "Alt" else 1
                for d in D:
                    Lv = L + d
                    v = mer.get(Lv)
                    if not v or not v[i] or top == Lv:
                        continue
                    tut = top < Lv if taraf == "Alt" else top > Lv
                    r = (tut, (v[i] - 1) * .88 if tut else -1, v[i])
                    G[(taraf, ar, d)].append(r)
                    if d == 0:
                        Z[(dl, taraf, ar)].append(r)

print(f"maç (sonuçlu) {len(mac_n)} · bunların teyitli sonucu {len(mac_n & teyitli)} (diğerleri canlıda son görülen skor){' · pazar: ' + FILTRE if FILTRE else ''}")
print("Not: Alt için +d = Volkano'da daha YÜKSEK barem (kolay), Üst için -d kolay. Hücre: ROI% (n)")
for taraf in ("Alt", "Üst"):
    print(f"\n== {taraf} · değer × barem kaydırma · ROI% (n) ==")
    print(f"{'değer':<10}" + "".join(f"{d:>+10d}" for d in D))
    for ar in DV:
        s = f"{ar[0]:.2f}-{ar[1]:.2f}"
        for d in D:
            X = G.get((taraf, ar, d), [])
            s += f"{(f'{100*sum(x[1] for x in X)/len(X):+.0f} ({len(X)})') if X else '-':>10}"
        print(s)
    print(f"\n== {taraf} · İSABET % (aynı tablo) ==")
    for ar in DV:
        s = f"{ar[0]:.2f}-{ar[1]:.2f}"
        for d in D:
            X = G.get((taraf, ar, d), [])
            s += f"{(f'{100*sum(x[0] for x in X)/len(X):.0f}%') if X else '-':>10}"
        print(s)
print("\n== ZAMAN DİLİMİ · aynı barem (d=0) · isabet / ROI (n) ==")
for k in sorted(Z, key=lambda x: (x[1], x[0], x[2])):
    X = Z[k]
    if len(X) >= 3:
        print(f"{k[1]:<4}{k[0]:<12}{k[2][0]:.2f}-{k[2][1]:.2f}  {100*sum(x[0] for x in X)/len(X):>4.0f}%  {100*sum(x[1] for x in X)/len(X):>+5.0f}%  ({len(X)})")
