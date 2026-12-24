"""Wingo geçmiş veri derin tarama — SADECE OKUR (psql ile CSV okur, yazmaz).
Soru: 52 bin çekilişte (1) bazı sayılar ilk sıralarda daha sık mı? (2) ZAMANA göre (başlama saati/dakika/saniye, gün) bazı sayılar
ilk sıralarda mı geliyor? (3) önceki çekiliş etkisi var mı? HER bulgu öğrenme (ilk %70) -> TEST (son %30) ile sınanır:
öğrenmede 'sıcak' çıkan 8 sayı testte de ilk topta %16.7'nin (rastgele) belirgin üstündeyse gerçek, değilse şans."""
import csv, io, math, os, re, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
U = re.search(r"postgresql://[^\"' \n]+", open("/root/wingo-oracle/.env").read()).group(0)


def q(sql):
    out = subprocess.run(["psql", U, "-At", "-F", "\t", "-P", "pager=off", "-c", sql], capture_output=True, text=True).stdout
    return [l.split("\t") for l in out.splitlines() if l]


D = []
for rid, rnd, wk, nums, ts in q("SELECT id, round, week_number, all_numbers, created_at FROM draws WHERE all_numbers IS NOT NULL ORDER BY id"):
    try:
        n = [int(x) for x in nums.split(",")]
    except ValueError:
        continue
    if len(n) == 35:
        D.append(dict(round=int(rnd or 0), wk=int(wk or 0), n=n, ts=datetime.fromisoformat(ts[:19])))
print("çekiliş:", len(D), "·", D[0]["ts"], "->", D[-1]["ts"])
ST = defaultdict(list)
for rn, sd in q("SELECT DISTINCT round_number, start_datetime FROM round_uuids"):
    try:
        ST[int(rn)].append(datetime.fromisoformat(sd[:19]))
    except ValueError:
        pass
eslesen = 0
for d in D:                                            # başlama zamanı: aynı round no, kayıttan önceki en yakın (UTC; kayıt saati de UTC)
    c = [s for s in ST.get(d["round"], []) if timedelta(0) <= d["ts"] - s <= timedelta(minutes=12)]
    d["st"] = max(c) if c else None
    eslesen += d["st"] is not None
print("başlama zamanı eşleşen:", eslesen)
n0 = int(len(D) * .7)
TR, TE = D[:n0], D[n0:]


def ki2_p(obs, exp):
    k = sum((o - e) ** 2 / e for o, e in zip(obs, exp) if e > 0); df = len(obs) - 1
    z = ((k / df) ** (1 / 3) - (1 - 2 / (9 * df))) / math.sqrt(2 / (9 * df))
    return k, 0.5 * math.erfc(z / math.sqrt(2))


print("\n=== 1) Sayıların ilk topa / ilk 6'ya gelme sıklığı (rastgele: ilk top 1/48=%2.08, ilk 6'da %12.5) ===")
for ad, K in (("ilk top", 1), ("ilk 6", 6)):
    C = Counter(x for d in D for x in d["n"][:K]); tot = sum(C.values())
    k, p = ki2_p([C[i] for i in range(1, 49)], [tot / 48] * 48)
    sic = sorted(range(1, 49), key=lambda i: -C[i])
    print(f"  {ad}: ki² p = {p:.4f} ({'anlamlı fark' if p < .01 else 'rastgeleyle uyumlu'}) · en sık 8: {[(i, round(100*C[i]*K/tot/K*48/48*1,2)) for i in sic[:8]]}")
C35 = Counter(x for d in D for x in d["n"]); print("  35 topa çıkma (rastgele %72.9): 1-37 ort", round(100 * sum(C35[i] for i in range(1, 38)) / 37 / len(D), 2), "% · 38-48 ort", round(100 * sum(C35[i] for i in range(38, 49)) / 11 / len(D), 2), "%")


def sina(ad, grup, K=1, top=8, enaz=150):
    """grup(d) -> anahtar. Öğrenmede her anahtar için ilk K topta en sık 'top' sayı; testte aynı anahtarda ilk top bu sayılardan mı?"""
    G = defaultdict(Counter); N = Counter()
    for d in TR:
        g = grup(d)
        if g is None:
            continue
        N[g] += 1
        for x in d["n"][:K]:
            G[g][x] += 1
    w = n = 0; detay = []
    for d in TE:
        g = grup(d)
        if g is None or N[g] < enaz:
            continue
        s = {x for x, _ in G[g].most_common(top)}
        n += 1; w += d["n"][0] in s
    beklenen = 100 * top / 48
    print(f"  {ad:<44} test n {n:>6} · ilk top seçilen {top} sayıda: {100*w/max(1,n):5.2f}%  (rastgele {beklenen:.2f}%)  {'<<< FARK' if n and abs(100*w/n - beklenen) > 2.5 * 100*math.sqrt((top/48)*(1-top/48)/n) else ''}")


print("\n=== 2) ZAMAN / BAĞLAM -> ilk top (öğrenmede sıcak 8, testte isabet) ===")
sina("hiç koşul yok (genel sıcak 8)", lambda d: 0)
sina("saat (UTC)", lambda d: d["ts"].hour)
sina("haftanın günü", lambda d: d["ts"].weekday())
sina("başlama saniyesi", lambda d: d["st"].second if d["st"] else None)
sina("başlama dakikası", lambda d: d["st"].minute if d["st"] else None)
sina("başlama dk mod 10", lambda d: d["st"].minute % 10 if d["st"] else None)
sina("başlama (dk*60+sn) mod 228 / 12'lik", lambda d: ((d["st"].minute * 60 + d["st"].second) % 228) // 19 if d["st"] else None)
sina("round no mod 10", lambda d: d["round"] % 10)
sina("round no mod 48", lambda d: d["round"] % 48)
print("\n=== 3) ÖNCEKİ ÇEKİLİŞ -> ilk top ===")
P = {id(D[i]): D[i - 1] for i in range(1, len(D))}
sina("önceki ilk top", lambda d: P[id(d)]["n"][0] if id(d) in P else None, enaz=600)
sina("önceki ilk top rengi (mod 8)", lambda d: P[id(d)]["n"][0] % 8 if id(d) in P else None)
sina("önceki son top (35.)", lambda d: P[id(d)]["n"][34] if id(d) in P else None, enaz=600)
w = sum(1 for i in range(1, len(D)) if D[i]["n"][0] in D[i - 1]["n"][:6]); print(f"  önceki ilk 6'dan biri ilk top: {100*w/(len(D)-1):.2f}% (rastgele 12.50%)")
w = sum(1 for i in range(1, len(D)) if D[i]["n"][0] not in D[i - 1]["n"]); print(f"  önceki çekilişte ÇIKMAYAN 13'ten biri ilk top: {100*w/(len(D)-1):.2f}% (rastgele 27.08%)")
print("\n=== 4) 6/6 için: öğrenmede en sık ilk-6 sayılarından 6'lı -> testte 6/6 (rastgele %13.2) ===")
for ad, grup in (("genel", lambda d: 0), ("saat", lambda d: d["ts"].hour), ("başlama saniyesi", lambda d: d["st"].second if d["st"] else None)):
    G = defaultdict(Counter)
    for d in TR:
        g = grup(d)
        if g is not None:
            for x in d["n"]:
                G[g][x] += 1
    w = n = 0
    for d in TE:
        g = grup(d)
        if g is None or g not in G:
            continue
        s = [x for x, _ in G[g].most_common(6)]
        n += 1; w += all(x in d["n"] for x in s)
    print(f"  {ad:<20} test n {n} · 6/6 {100*w/max(1,n):.2f}%")
