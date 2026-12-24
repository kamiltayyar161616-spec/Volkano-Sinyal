"""Yüksek oranlı İY/MS (2/1, 1/2, 1/0, 2/0) önceden bilinebilir mi? Takımların DÖNÜŞ geçmişi testi. SADECE OKUR.
NowGoal 20 bin maç. Beklenen = piyasa ihtimaline (keskin büro konsensüsü) göre o İY/MS'in geçmiş sıklığı.
Grup = ev sahibinin son 20 maçında o deseni (kendi bakışıyla) kaç kez yaşadığı + deplasmanın aynı deseni kaç kez yaşadığı.
Ör. 2/1 için: ev sahibi 'ilk yarı geride -> kazandı' + deplasman 'ilk yarı önde -> kaybetti' sayısı.
Gerçek sıklık beklenenin belirgin üstündeyse -> önceden bilinebilir (değer var)."""
import json, sqlite3
from collections import Counter, defaultdict
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True)
OPS = [f"{a}/{b}" for a in "102" for b in "102"]
ia = lambda h, a: "1" if h > a else "2" if a > h else "0"
M = []
for home, away, sj, mj, hh, ha, fh, fa in c.execute(
        "SELECT home, away, stats_json, market_json, ht_h, ht_a, ft_h, ft_a FROM ng_match "
        "WHERE stats_json IS NOT NULL AND ht_h IS NOT NULL AND ft_h IS NOT NULL AND market_json IS NOT NULL"):
    try:
        p = json.loads(mj).get("p"); s = json.loads(sj)
    except Exception:
        continue
    if p and len(p) == 3:
        M.append(dict(home=home, away=away, p=p, s=s, y=f"{ia(hh, ha)}/{ia(fh, fa)}"))
print("maç:", len(M))
kutu = lambda p, w: (round(p[0] / w), round(p[2] / w))
T1, T2, GEN = defaultdict(Counter), defaultdict(Counter), Counter()
for m in M:
    T1[kutu(m["p"], .04)][m["y"]] += 1; T2[kutu(m["p"], .10)][m["y"]] += 1; GEN[m["y"]] += 1


def pA(m):
    a, b = T1[kutu(m["p"], .04)], T2[kutu(m["p"], .10)]
    na, nb, ng = sum(a.values()), sum(b.values()), sum(GEN.values())
    return {o: (a[o] + 20 * ((b[o] + 5 * GEN[o] / ng) / (nb + 5))) / (na + 20) for o in OPS}


def desen(L, ad):
    C, n = Counter(), 0
    for x in L or []:
        try:
            ev = x["home"] == ad
            if not ev and x["away"] != ad:
                continue
            (h1, a1), (h2, a2) = x["ht"], x["ft"]
        except Exception:
            continue
        r = lambda h, a: ("G" if h > a else "M" if a > h else "B") if ev else ("G" if a > h else "M" if h > a else "B")
        C[r(h1, a1) + r(h2, a2)] += 1; n += 1
    return C, n


EV = {"1": "G", "0": "B", "2": "M"}; DP = {"1": "M", "0": "B", "2": "G"}
HEDEF = {"2/1": "dönüş (ev geriden kazandı)", "1/2": "dönüş (dep geriden kazandı)", "1/0": "ev öndeydi -> berabere", "2/0": "dep öndeydi -> berabere"}
for o, ad in HEDEF.items():
    G = defaultdict(lambda: [0, 0.0, 0])
    for m in M:
        ch, nh = desen(m["s"].get("home_last"), m["home"]); ca, na = desen(m["s"].get("away_last"), m["away"])
        if nh < 8 or na < 8:
            continue
        k = ch[EV[o[0]] + EV[o[2]]] + ca[DP[o[0]] + DP[o[2]]]
        b = "0" if k == 0 else "1" if k == 1 else "2" if k == 2 else "3" if k == 3 else "4+"
        g = G[b]; g[0] += 1; g[1] += pA(m)[o]; g[2] += m["y"] == o
    print(f"\n== {o} · {ad} — iki takımın son 20 maçında bu desen kaç kez? ==")
    print(f"{'kez':<5}{'maç':>7}{'beklenen':>10}{'gerçek':>9}{'gerçek/beklenen':>17}{'adil oran':>11}")
    for b in ("0", "1", "2", "3", "4+"):
        n, e, w = G[b]
        if n:
            print(f"{b:<5}{n:>7}{100*e/n:>9.1f}%{100*w/n:>8.1f}%{(w/e if e else 0):>16.2f}x{(n/w if w else 0):>11.1f}")
print("\nNot: gerçek/beklenen 1.00 = piyasa zaten biliyor. 1.20+ ve çok maçta tutarlıysa avantaj olabilir. 'adil oran' = o grupta gerçek sıklığın oranı.")
