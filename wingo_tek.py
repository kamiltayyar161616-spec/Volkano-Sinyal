"""Wingo tek sayı: aynı sayıya iki bahis birden (ilk sayı 45x + ilk 5'te 8x). Kaç turda gelir, kazandırır mı? SADECE OKUR, bahis yok.   python3 /root/wingo_tek.py
Her yöntem sadece o çekilişten ÖNCEKİ veriyi kullanır. Vergi: kârdan %12, kazanan bahis başına."""
import math, os, re, subprocess
from collections import Counter, deque
if os.environ.get("WG_TEST"): import random; random.seed(3); D = [random.sample(range(1, 49), 35) for _ in range(20000)]
else:
    U = re.search(r"postgresql://[^\"' \n]+", open("/root/wingo-oracle/.env").read()).group(0); D = []
    for l in subprocess.run(["psql", U, "-At", "-P", "pager=off", "-c", "SELECT all_numbers FROM draws WHERE all_numbers IS NOT NULL ORDER BY id"], capture_output=True, text=True).stdout.splitlines():
        n = [int(x) for x in l.split(",") if x.strip().isdigit()][:35]
        if len(n) == 35 and len(set(n)) == 35 and all(1 <= x <= 48 for x in n): D.append(n)
N = len(D); A, B = 1 + 44 * .88, 1 + 7 * .88; son = int(N * .7); print(f"çekiliş {N} · vergili ödeme: ilk sayı {A:.2f}x, ilk 5 {B:.2f}x · başa baş: ilk sayı %{100/A:.2f} (rastgele %2.08), ilk 5 %{100/B:.2f} (rastgele %10.42)")
for ad, k in (("ilk sayı", 1), ("ilk 5", 5)):
    C = Counter(x for n in D for x in n[:k]); e = k * N / 48; S = sorted(range(1, 49), key=lambda i: -C[i]); k2 = sum((C[i] - e) ** 2 / e for i in range(1, 49)) * 47 / (48 - k); z = ((k2 / 47) ** (1 / 3) - (1 - 2 / 423)) / math.sqrt(2 / 423)
    print(f"{ad}: en sık " + ", ".join(f"{i} (%{100*C[i]/N:.2f})" for i in S[:4]) + " · en az " + ", ".join(f"{i} (%{100*C[i]/N:.2f})" for i in S[-3:]) + f" · sayılar arası fark {'GERÇEK olabilir' if z > 2.6 else 'şansla uyumlu'} (z {z:+.1f})")
pos1, pos5 = {i: -1 for i in range(1, 49)}, {i: -1 for i in range(1, 49)}; c1, c5 = Counter(), Counter(); P = {w: (deque(), Counter(), Counter()) for w in (100, 500, 2000)}; gec1 = [Counter() for _ in range(49)]; R = {}; onc = None
def ek(ad, s, n, i):
    r = R.setdefault(ad, [0, 0, 0, 0, 0, 0, 0, 0]); a, b = n[0] == s, s in n[:5]; r[0] += 1; r[1] += a; r[2] += b
    if i >= son: r[3] += 1; r[4] += a; r[5] += b
    r[6] = 0 if b else r[6] + 1; r[7] = max(r[7], r[6])
for i, n in enumerate(D):
    if i >= 2000:
        ek("hep 7 (sabit sayı)", 7, n, i); ek("önceki turun ilk sayısı", onc[0], n, i); ek("önceki turun 2. sayısı", onc[1], n, i); ek("en uzun süredir ilk gelmeyen", min(pos1, key=pos1.get), n, i); ek("en uzun süredir ilk 5'te olmayan", min(pos5, key=pos5.get), n, i)
        ek("baştan beri en sık ilk sayı", max(c1, key=c1.get), n, i); ek("baştan beri ilk 5'te en sık", max(c5, key=c5.get), n, i); ek("baştan beri ilk 5'te en az", min(c5, key=c5.get), n, i)
        for w, (q, a, b) in P.items(): ek(f"son {w} turda ilk 5'te en sık", max(b, key=b.get), n, i); ek(f"son {w} turda en sık ilk sayı", max(a, key=a.get), n, i)
        if gec1[onc[0]]: ek("önceki ilk sayıdan sonra en sık gelen", gec1[onc[0]].most_common(1)[0][0], n, i)
    for w, (q, a, b) in P.items():
        q.append(n); a[n[0]] += 1; b.update(n[:5])
        if len(q) > w: x = q.popleft(); a[x[0]] -= 1; b.subtract(x[:5])
    pos1[n[0]] = i; c1[n[0]] += 1; c5.update(n[:5])
    for x in n[:5]: pos5[x] = i
    if onc: gec1[onc[0]][n[0]] += 1
    onc = n
print(f"\n{'seçim yöntemi':40}{'ilk sayı':>10}{'ilk 5':>8}{'ilk5 kaç turda':>15}{'en uzun bekleme':>16}{'net/100€':>10}{'son %30':>9}")
g = lambda t, a, b: 100 * ((a * A + b * B) / (2 * t) - 1)
for ad, r in sorted(R.items(), key=lambda x: -g(*x[1][:3])): print(f"{ad:40}{100*r[1]/r[0]:>9.2f}%{100*r[2]/r[0]:>7.2f}%{r[0]/max(r[2],1):>15.1f}{r[7]:>16}{g(*r[:3]):>+10.1f}{g(*r[3:6]):>+9.1f}")
T = 1 / 48; print(f"{'RASTGELE (teori)':40}{100*T:>9.2f}%{500*T:>7.2f}%{9.6:>15}{'':>16}{g(1, T, 5*T):>+10.1f}")
F = [n[0] for n in D]; son1 = {}; ara = []
for i, x in enumerate(F):
    if x in son1: ara.append(i - son1[x])
    son1[x] = i
ara.sort(); q = lambda p: ara[int(len(ara) * p)]; print(f"\nBir sayı ilk sayı olarak geldikten sonra tekrar ilk gelmesi: yarısı {q(.5)} turda, %90'ı {q(.9)} turda, en uzun {ara[-1]} tur")
print("\nBAHİS ARTIRMA (sabit 7, hem ilk sayı hem ilk 5; kasa 200 €, ilk bahis 0.20+0.20 €, ilk 5 gelince başa dön)")
for ad, kat in (("hep aynı bahis", 1.0), ("her kayıpta %10 artır", 1.1), ("her kayıpta %15 artır", 1.15), ("her kayıpta %25 artır", 1.25)):
    bat = kaz = 0; net = 0; oyun = 0
    for bas in range(0, N - 300, 300):
        k, b = 200.0, .2; oyun += 1
        for n in D[bas:bas + 300]:
            if 2 * b > k: bat += 1; break
            k -= 2 * b
            if 7 in n[:5]: k += b * B + (b * A if n[0] == 7 else 0); b = .2
            else: b *= kat
        net += k - 200; kaz += k > 200
    print(f"  {ad:24} 300 turluk {oyun} oyun · ortalama {net/oyun:+.1f} € · kârda biten %{100*kaz/oyun:.0f} · kasa yetmeyen %{100*bat/oyun:.0f}")
