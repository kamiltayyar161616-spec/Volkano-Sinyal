"""Wingo ödeme tablosuyla (Volkano ekranı 24.12) strateji testi — SADECE OKUR.
6 sayı oynanır; 6'sı da 35 topta çıkarsa ödeme = 6. sayının çıktığı SIRAYA göre kat (1-6. sıra 10000x ... 35. sıra 1x).
Teorik rastgele geri dönüş %101.9 (brüt) — Volkano vergisi %12 KAZANÇ başına (net kâr) düşülünce ~%91.
Test: ilk %70 öğrenme -> son %30 (~15.8 bin çekiliş). Stratejiler aynı test çekilişlerinde karşılaştırılır."""
import random, re, subprocess
from collections import Counter
U = re.search(r"postgresql://[^\"' \n]+", open("/root/wingo-oracle/.env").read()).group(0)
out = subprocess.run(["psql", U, "-At", "-P", "pager=off", "-c", "SELECT all_numbers FROM draws WHERE all_numbers IS NOT NULL ORDER BY id"], capture_output=True, text=True).stdout
D = []
for l in out.splitlines():
    try:
        n = [int(x) for x in l.split(",")]
    except ValueError:
        continue
    if len(n) == 35:
        D.append(n)
PAY = {**{k: 10000 for k in range(1, 7)}, 7: 7500, 8: 5000, 9: 2500, 10: 1000, 11: 500, 12: 300, 13: 200, 14: 150, 15: 100, 16: 90, 17: 80, 18: 70,
       19: 60, 20: 50, 21: 40, 22: 30, 23: 25, 24: 20, 25: 15, 26: 10, 27: 9, 28: 8, 29: 7, 30: 6, 31: 5, 32: 4, 33: 3, 34: 2, 35: 1}


def ode(sec, n):
    pos = {x: i + 1 for i, x in enumerate(n)}
    if all(s in pos for s in sec):
        return PAY[max(pos[s] for s in sec)]
    return 0


net = lambda p: p - 0.12 * (p - 1) if p > 1 else p
n0 = int(len(D) * .7)
TR, TE = D[:n0], D[n0:]
print(f"çekiliş {len(D)} · test {len(TE)}")


def rapor(ad, secici):
    br = nt = w = 0; buyuk = Counter()
    for i, n in enumerate(TE):
        s = secici(i)
        p = ode(s, n); br += p; nt += net(p); w += p > 0
        if p >= 100:
            buyuk[p] += 1
    k = len(TE)
    print(f"  {ad:<40} 6/6 {100*w/k:5.2f}% · brüt geri dönüş {100*br/k:6.1f}% · vergi sonrası {100*nt/k:6.1f}% · 100x+ : {dict(sorted(buyuk.items(), reverse=True))}")


C = Counter(x for n in TR for x in n[:6])
H6 = [x for x, _ in C.most_common(6)]
C35 = Counter(x for n in TR for x in n)
H6b = [x for x, _ in C35.most_common(6)]
print("öğrenmede ilk-6 en sık:", H6, "· 35'te en sık:", H6b)
random.seed(1)
R = [random.sample(range(1, 49), 6) for _ in TE]
rapor("rastgele 6 (her çekiliş yeni)", lambda i: R[i])
rapor("sabit: öğrenmede ilk-6'ya en sık gelen 6", lambda i: H6)
rapor("sabit: öğrenmede 35'te en sık çıkan 6", lambda i: H6b)
rapor("sabit: 38-48'den rastgele seçilmiş 6 (43..48)", lambda i: [43, 44, 45, 46, 47, 48])


def kayan(N, K=6):
    """her test çekilişi için son N çekilişin sayımı — artımlı (hızlı)"""
    A = TR + TE
    cnt = Counter(x for n in A[n0 - N:n0] for x in n[:K])
    SEC = []
    for i in range(len(TE)):
        SEC.append([x for x, _ in cnt.most_common(6)])
        j = n0 + i
        for x in A[j][:K]:
            cnt[x] += 1
        for x in A[j - N][:K]:
            cnt[x] -= 1
    return lambda i: SEC[i]


for N in (500, 2000, 10000):
    rapor(f"kayan: son {N} çekilişte ilk-6'ya en sık 6", kayan(N))
print("\nNot: 10000x/7500x gibi nadir isabetler sonucu tek başına oynatır; brüt %100 üstü tek başına yetmez, vergi sonrası %100 üstü ve 'rastgele'den belirgin iyi olmalı.")
