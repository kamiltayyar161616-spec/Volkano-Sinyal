"""09.12 kullanıcı: "iddaa'nın ucuz verdiği seçenekler tutuyor mu?" — İddaa Sinyal'i tetikleyen ucuz seçeneğin KENDİSİ
(ör. Ev gol Üst 0.5 @1.30, MS 1 @1.30, KG Var) maç sonunda tuttu mu, iddaa'nın o oranıyla oynansa ROI ne. SADECE OKUR.
Kullanım: python3 iddaa_ucuz_tut.py"""
from collections import defaultdict

import canli_madenci as CM
import iddaa_sinyal as I


def tuttu(x, h, a):
    st, n, L = x["st"], x["n"], x["L"]
    if st == "203":
        return h > L
    if st == "207":
        return a > L
    if st == "4":
        return {"1": h > a, "0": h == a, "X": h == a, "2": h < a}.get(n)
    if st == "131":
        return h > 0 and a > 0
    return None


M = defaultdict(list)
for l in open(I.TT, encoding="utf-8", errors="ignore"):
    x = I.kayit(l)
    if x:
        M[x["iid"]].append(x)
K = {i: (next((r["mid"] for r in R if r["mid"]), None), min(r["t"] for r in R), max(r["g1"] for r in R), max(r["g2"] for r in R)) for i, R in M.items()}
S = CM.sonuclar(K)
O = []
for i, R in M.items():
    r = S.get(i)
    if not r or r[0] is None:
        continue
    R.sort(key=lambda z: z["t"])
    gor = set()
    for x in R:
        if x["odd"] * x["p"] > I.ESIK or not 0.03 <= x["p"] <= 0.97 or x["dk"] > 85:
            continue
        y = I.yon(x["st"], x["n"], x["L"], x["g1"], x["g2"])
        if not y:
            continue
        k = (x["st"], x["n"], x["L"], x["g1"], x["g2"])
        if k in gor:
            continue
        gor.add(k)
        w = tuttu(x, r[0], r[1])
        if w is None or r[0] < x["g1"] or r[1] < x["g2"]:
            continue
        O.append(dict(dk=x["dk"], pazar=I.SEC_AD.get(x["st"], x["st"]), odd=x["odd"], p=x["p"], w=w))


def satir(ad, L):
    n = len(L)
    if n < 5:
        return
    w = sum(o["w"] for o in L)
    roi = sum((o["odd"] - 1) if o["w"] else -1 for o in L) / n
    print(f"  {ad:28} n={n:4d} · tuttu %{100 * w / n:3.0f} · Pinnacle %{100 * sum(o['p'] for o in L) / n:3.0f} · "
          f"iddaa ort oran {sum(o['odd'] for o in L) / n:5.2f} · iddaa'da oynansa ROI {100 * roi:+4.0f}%")


print(f"=== iddaa'nın UCUZ verdiği seçenekler (İddaa Sinyal tetikleyicileri) · {len(O)} seçenek ===")
for b, f in (("0-30'", lambda o: o["dk"] < 31), ("31-60'", lambda o: 31 <= o["dk"] < 61), ("61-85'", lambda o: o["dk"] >= 61)):
    print(f"{b}:")
    for pz in ("Ev gol Üst", "Dep gol Üst", "MS", "KG Var"):
        satir(pz, [o for o in O if f(o) and o["pazar"] == pz])
    satir("HEPSİ", [o for o in O if f(o)])
