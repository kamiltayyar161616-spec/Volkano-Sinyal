"""İY/MS kazananı bilebilir miyiz? NowGoal 23 bin maç: piyasa ihtimali (keskin büro konsensüsü) + takımların kendi İY/MS geçmişi.
SADECE OKUR. Zaman sıralı: ilk %70 öğrenme, son %30 test. Ölçü: en olası 1/2/3 seçeneğin isabeti (isabet odaklı, oran yok).
A = sadece piyasa (p1,p2 kutusuna göre geçmiş İY/MS dağılımı) · T = sadece takım geçmişi · A+T karışım (ağırlık öğrenme setinde seçilir)."""
import json, sqlite3, sys
from collections import Counter, defaultdict
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True)
OPS = [f"{a}/{b}" for a in "102" for b in "102"]
ia = lambda h, a: "1" if h > a else "2" if a > h else "0"
M = []
for mid, home, away, ko, sj, mj, hh, ha, fh, fa in c.execute(
        "SELECT mid, home, away, kickoff_utc, stats_json, market_json, ht_h, ht_a, ft_h, ft_a FROM ng_match "
        "WHERE stats_json IS NOT NULL AND ht_h IS NOT NULL AND ft_h IS NOT NULL AND market_json IS NOT NULL ORDER BY kickoff_utc"):
    try:
        p = json.loads(mj).get("p"); s = json.loads(sj)
    except Exception:
        continue
    if not p or len(p) != 3:
        continue
    M.append(dict(home=home, away=away, p=p, s=s, y=f"{ia(hh, ha)}/{ia(fh, fa)}"))
print("maç:", len(M))


def kutu(p, w):
    return (round(p[0] / w), round(p[2] / w))


def takim(L, ad, venue):
    """takımın geçmiş maçlarından kendi bakışıyla İY/MS sayımı: 'G'(galip) 'B' 'M' -> ev için 1/0/2, dep için ters"""
    C = Counter()
    for x in L or []:
        try:
            ev = x["home"] == ad
            if not ev and x["away"] != ad:
                continue
            if venue == "ev" and not ev or venue == "dep" and ev:
                continue
            (h1, a1), (h2, a2) = x["ht"], x["ft"]
        except Exception:
            continue
        r = lambda h, a: ("G" if h > a else "M" if a > h else "B") if ev else ("G" if a > h else "M" if h > a else "B")
        C[r(h1, a1) + r(h2, a2)] += 1
    return C


ES = {"G": "1", "B": "0", "M": "2"}; DS = {"G": "2", "B": "0", "M": "1"}
n0 = int(len(M) * 0.7)
TR, TE = M[:n0], M[n0:]
# A: piyasa kutusu -> İY/MS dağılımı (ince kutu, az veri varsa kaba kutuya geri çekil)
T1, T2 = defaultdict(Counter), defaultdict(Counter)
GEN = Counter(m["y"] for m in TR)
for m in TR:
    T1[kutu(m["p"], .04)][m["y"]] += 1; T2[kutu(m["p"], .10)][m["y"]] += 1


def pA(m):
    a, b = T1.get(kutu(m["p"], .04), Counter()), T2.get(kutu(m["p"], .10), Counter())
    na, nb, ng = sum(a.values()), sum(b.values()), sum(GEN.values())
    return {o: (a[o] + 20 * ((b[o] + 5 * GEN[o] / ng) / (nb + 5))) / (na + 20) for o in OPS}


def pT(m, venue=True):
    ch = takim(m["s"].get("home_last"), m["home"], "ev" if venue else None)
    ca = takim(m["s"].get("away_last"), m["away"], "dep" if venue else None)
    d = Counter()
    for k, v in ch.items():
        d[ES[k[0]] + "/" + ES[k[1]]] += v
    for k, v in ca.items():
        d[DS[k[0]] + "/" + DS[k[1]]] += v
    n = sum(d.values())
    return {o: (d[o] + 1) / (n + 9) for o in OPS}, n


def degerlendir(L, f):
    H = Counter(); n = 0
    for m in L:
        P = f(m)
        if P is None:
            continue
        s = sorted(OPS, key=lambda o: -P[o]); n += 1
        for k in (1, 2, 3):
            H[k] += m["y"] in s[:k]
    return {k: 100 * H[k] / max(1, n) for k in (1, 2, 3)}, n


def karisim(w, venue=True, log=True):
    def f(m):
        a = pA(m); t, n = pT(m, venue)
        if log:                                       # çarpımsal: piyasa × (takım / genel)^w
            gn = sum(GEN.values())
            return {o: a[o] * ((t[o] / (GEN[o] / gn)) ** w) for o in OPS}
        return {o: (1 - w) * a[o] + w * t[o] for o in OPS}
    return f


print(f"\n=== TEST (son yüzde 30, n {len(TE)}) — en olası 1 / 2 / 3 isabeti ===")
r, n = degerlendir(TE, pA); print(f"A  sadece piyasa              : {r[1]:.1f}% / {r[2]:.1f}% / {r[3]:.1f}%   (n {n})")
r, n = degerlendir(TE, lambda m: pT(m)[0]); print(f"T  sadece takım (ev/dep)      : {r[1]:.1f}% / {r[2]:.1f}% / {r[3]:.1f}%")
r, n = degerlendir(TE, lambda m: pT(m, False)[0]); print(f"T  sadece takım (tüm maçlar)  : {r[1]:.1f}% / {r[2]:.1f}% / {r[3]:.1f}%")
en = None
for venue in (True, False):
    for log in (True, False):
        for w in ((0.1, 0.2, 0.35, 0.5, 0.75, 1.0) if log else (0.1, 0.2, 0.3, 0.4)):
            rt, _ = degerlendir(TR[-6000:], karisim(w, venue, log))
            if en is None or rt[3] > en[0][3]:
                en = (rt, w, venue, log)
rt, w, venue, log = en
r, n = degerlendir(TE, karisim(w, venue, log))
print(f"A+T en iyi (öğrenmede seçildi: w={w}, {'ev/dep' if venue else 'tüm'}, {'çarpım' if log else 'toplam'}): {r[1]:.1f}% / {r[2]:.1f}% / {r[3]:.1f}%")
print("\n=== Favori netliğine göre (test, en olası 3) ===")
for ad, f in (("A piyasa", pA), ("A+T", karisim(w, venue, log))):
    for a_, b_ in ((0.6, 1), (0.45, 0.6), (0.35, 0.45), (0, 0.35)):
        L = [m for m in TE if a_ <= max(m["p"][0], m["p"][2]) < b_]
        rr, nn = degerlendir(L, f)
        print(f"  {ad:<9} favori ihtimali {a_:.2f}-{b_:.2f}: ilk1 {rr[1]:.1f}% · ilk3 {rr[3]:.1f}%  (n {nn})")
print("\nGenel İY/MS dağılımı (öğrenme):", {o: f"{100*GEN[o]/sum(GEN.values()):.1f}%" for o in sorted(OPS, key=lambda o: -GEN[o])})
