"""Wingo 'Number Among First Five' @8.00 — SADECE OKUR. İlk 5 topta çıkacak sayıyı bilebiliyor muyuz?  python3 /root/wingo_ilk5.py
Rastgele: 5/48 = %10.42 · başabaş vergisiz %12.50 · kârdan %12 vergiyle %13.97. Her yöntem SADECE o çekilişten önceki veriyi kullanır."""
import math, os, re, subprocess
from collections import Counter, deque
from datetime import datetime
if os.environ.get("WG_TEST"):
    q = __import__("wg_sahte").q
else:
    U = re.search(r"postgresql://[^\"' \n]+", open("/root/wingo-oracle/.env").read()).group(0)

    def q(sql):
        r = subprocess.run(["psql", U, "-At", "-F", "|", "-P", "pager=off", "-c", sql], capture_output=True, text=True)
        if r.stderr:
            print("SQL:", r.stderr[:200])
        return [l.split("|") for l in r.stdout.splitlines() if l]
ORAN, P0 = 8.0, 5 / 48
NET = 1 + (ORAN - 1) * .88
D = []
for i, gr, a, ts in q("SELECT id, global_round, all_numbers, created_at FROM draws WHERE all_numbers IS NOT NULL ORDER BY id"):
    n = [int(x) for x in a.split(",") if x.strip().isdigit()][:35]
    if len(n) == 35 and len(set(n)) == 35 and all(1 <= x <= 48 for x in n):
        D.append((gr, n, datetime.fromisoformat(ts[:19])))
N = len(D); son = int(N * .7)
print(f"çekiliş {N} · {D[0][2]:%d.%m.%Y} - {D[-1][2]:%d.%m.%Y} · öğrenme ilk %70, TEST son %30 ({N - son})")


def satir(ad, w, n):
    if n < 200:
        print(f"  {ad:46} {n:7} yetersiz"); return
    p = w / n; z = (p - P0) / math.sqrt(P0 * (1 - P0) / n)
    print(f"  {ad:46} {n:7} · %{100*p:5.2f} (z {z:+4.1f}) · vergisiz {100*(p*ORAN-1):+6.1f}% · vergili {100*(p*NET-1):+6.1f}%" + ("  <<< ARTIDA" if p * NET > 1 else ""))


print("\n== 1) SAYILARIN İLK 5'E GİRME SIKLIĞI (tüm veri)")
C = Counter(x for _, n, _ in D for x in n[:5]); e = 5 * N / 48
k = sum((C[i] - e) ** 2 / e for i in range(1, 49)) * 47 / 43
z = ((k / 47) ** (1 / 3) - (1 - 2 / (9 * 47))) / math.sqrt(2 / (9 * 47))
S = sorted(range(1, 49), key=lambda i: -C[i])
print("  en sık :", ", ".join(f"{i} (%{100*C[i]/N:.2f})" for i in S[:6])); print("  en az  :", ", ".join(f"{i} (%{100*C[i]/N:.2f})" for i in S[-6:]))
print(f"  48 sayı arasındaki fark {'GERÇEK görünüyor' if z > 2.6 else 'şansla uyumlu'} (z {z:+.1f})")
print("\n== 2) ÖĞRENMEDE EN SIK SAYILAR -> TESTTE")
CT = Counter(x for _, n, _ in D[:son] for x in n[:5]); T = [x for x, _ in CT.most_common(48)]
for m in (1, 3, 5, 10):
    satir(f"en sık {m} sayı {T[:m] if m < 6 else ''}", sum(x in n[:5] for _, n, _ in D[son:] for x in T[:m]), m * (N - son))
satir("38-48 arası sayılar", sum(38 <= x <= 48 for _, n, _ in D[son:] for x in n[:5]), 11 * (N - son))

print("\n== 3) HER ÇEKİLİŞTE GEÇMİŞE BAKIP SEÇMEK (1 sayı, tüm veri ve son %30)")
R = {}


def yaz(ad, i, sec):
    if sec is None:
        return
    w = sec in D[i][1][:5]; r = R.setdefault(ad, [0, 0, 0, 0]); r[0] += w; r[1] += 1
    if i >= son:
        r[2] += w; r[3] += 1


PEN = {50: deque(), 200: deque(), 1000: deque(), 5000: deque()}; W = {k: Counter() for k in PEN}
G, sonra, saat = {i: -1 for i in range(1, 49)}, {}, {}
for i, (_, n, ts) in enumerate(D):
    if i:
        p = D[i - 1][1]
        for k in PEN:
            if len(PEN[k]) == k:
                yaz(f"son {k} çekilişte en SICAK", i, max(range(1, 49), key=lambda x: (W[k][x], -x)))
                yaz(f"son {k} çekilişte en SOĞUK", i, min(range(1, 49), key=lambda x: (W[k][x], x)))
        if i > 500:
            yaz("en uzun süredir ilk 5'e girmeyen", i, min(G, key=G.get))
        yaz("önceki çekilişin ilk topu", i, p[0]); yaz("önceki çekilişin 5. topu", i, p[4]); yaz("önceki çekilişin son topu", i, p[34])
        yaz("önceki çekilişte çıkmayanlardan biri", i, min(set(range(1, 49)) - set(p)))
        if i > 1 and set(p[:5]) & set(D[i - 2][1][:5]):
            yaz("son iki çekilişte de ilk 5'te olan", i, min(set(p[:5]) & set(D[i - 2][1][:5])))
        a = sonra.setdefault(p[0], Counter())
        if i > 5000:
            yaz("önceki ilk toptan SONRA en sık gelen", i, a.most_common(1)[0][0] if a else None)
        b = saat.setdefault(ts.hour, Counter())
        if i > 5000:
            yaz("bu SAATTE en sık gelen", i, b.most_common(1)[0][0] if b else None)
        a.update(n[:5]); b.update(n[:5])
    for x in n[:5]:
        G[x] = i
    for k in PEN:
        PEN[k].append(n[:5]); W[k].update(n[:5])
        if len(PEN[k]) > k:
            W[k].subtract(PEN[k].popleft())
for ad, (w, n, w2, n2) in R.items():
    satir(ad, w, n)
    if n2 >= 200 and w / n > P0 * 1.05:
        satir("    └ son %30", w2, n2)

print("\n== 4) BİZİM SİSTEMİN TAHMİNLERİ (gerçek ilk 5 top ile, sayı başına)")
DR = {}
for gr, n, _ in D:
    if gr:
        DR[gr] = n
KOL = {r[0] for r in q("SELECT column_name FROM information_schema.columns WHERE table_name='predictions'")}
for kol, ad in (("pred_first5", "İlk 5 adayları"), ("pred_first", "İlk top adayları"), ("pred_certain8", "Kesin 8"), ("pred_certain6", "Kesin 6-A"), ("pred_certain6b", "Kesin 6-B"),
                ("pred_certain6c", "Kesin 6-C"), ("pred_certain6d", "Kesin 6-D"), ("pred_certain6e", "Kesin 6-E")):
    if kol not in KOL:
        continue
    w = n = 0; gor = set()
    for gr, t in q(f"SELECT DISTINCT ON (global_round) global_round, {kol} FROM predictions WHERE {kol} IS NOT NULL AND {kol} <> '' AND global_round IS NOT NULL ORDER BY global_round, id"):
        if gr in DR:
            for x in {int(v) for v in t.split(",") if v.strip().isdigit()}:
                n += 1; w += x in DR[gr][:5]
    satir(ad, w, n)
print(f"\nKural: vergili artı VE z ≥ 3 VE son %30'da da artı olmayan yöntem oynanmaz. Rastgele beklenen: vergisiz {100*(P0*ORAN-1):+.1f}%, vergili {100*(P0*NET-1):+.1f}%.")
