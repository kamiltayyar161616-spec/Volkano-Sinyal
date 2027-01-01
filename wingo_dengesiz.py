"""Wingo'da bazı sayılar 35'in içine gerçekten daha sık mı giriyor, 6 sayılı kuponda vergiden sonra kazandırır mı? SADECE OKUR, bahis yok, kayıt yok."""
import calendar, math, os, re, subprocess, sys, time
sys.path[:0] = [p for p in ("/root/tam_tarama/lib", "/root/wingo_tarama/lib") if os.path.isdir(p)]
import numpy as np
SABIT = [32, 38, 39, 40, 46, 47]; PAY = {**{k: 10000 for k in range(1, 7)}, **dict(zip(range(7, 36), (7500, 5000, 2500, 1000, 500, 300, 200, 150, 100, 90, 80, 70, 60, 50, 40, 30, 25, 20, 15, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1)))}
NET = np.array([0] + [1 + (PAY[k] - 1) * .88 for k in range(1, 36)] + [0.])
if os.environ.get("WG_TEST"):
    r = np.random.default_rng(3); n = 55000; w = np.ones(48); w[[x - 1 for x in SABIT]] = float(os.environ["WG_TEST"]); F = (r.exponential(size=(n, 48)) / w).argsort(1)[:, :35] + 1; T = calendar.timegm((2026, 8, 3, 0, 0, 0)) + np.arange(n) * 236.
else:
    U = re.search(r"postgresql://[^\"' \n]+", open("/root/wingo-oracle/.env").read()).group(0); R = []
    for l in subprocess.run(["psql", U, "-At", "-F", "|", "-P", "pager=off", "-c", "SELECT all_numbers, created_at FROM draws WHERE all_numbers IS NOT NULL ORDER BY id"], capture_output=True, text=True).stdout.splitlines():
        try: a, c = l.split("|"); n = [int(x) for x in a.split(",") if x.strip()][:35]; t = calendar.timegm(time.strptime(c[:19], "%Y-%m-%d %H:%M:%S"))
        except ValueError: continue
        if len(set(n)) == 35 and min(n) > 0 and max(n) < 49: R.append((n, t))
    F = np.array([x[0] for x in R]); T = np.array([x[1] for x in R], float)
N = len(F); pos = np.full((N, 48), 36, np.int16); pos[np.arange(N)[:, None], F - 1] = np.arange(1, 36); ic = pos < 36; P0 = math.comb(35, 6) / math.comb(48, 6); g = lambda t: time.strftime("%d.%m", time.gmtime(t + 10800))


def kupon(s, m):
    k = pos[m][:, [x - 1 for x in s]].max(1); v = NET[k]; t = k < 36; n = len(k); return n, 100 * t.mean(), 196 * (P0 * (1 - P0) / n) ** .5, 100 * v.mean(), 196 * v.std() / n ** .5, 100 * np.where(k > 12, v, 0).mean()


def satir(ad, s, m): n, p, e, r, h, o = kupon(s, m); print(f"  {ad:26}{n:>7} tur · 6'sı da geldi %{p:5.2f} (rastgele 13.23 ±{e:.2f}) · her 100'den geri dönen {r:6.1f} ±{h:.0f} · büyük ikramiyesiz {o:5.1f}")


print(f"{N} çekiliş ({g(T[0])} - {g(T[-1])})"); h = N // 2; a, b = ic[:h].mean(0), ic[h:].mean(0); c = np.corrcoef(a, b)[0, 1]
print(f"\n1) EĞİLİM KALICI MI? Sayıların ilk yarı ve ikinci yarı sıklıkları ne kadar benziyor: {c:+.2f}  (rastgelede 0 civarı, en çok ±0.29)")
o = np.argsort(-a); print(f"  ilk yarıda en sık 10: {', '.join(str(x + 1) for x in o[:10])} → ilk yarı %{100 * a[o[:10]].mean():.2f}, İKİNCİ yarı %{100 * b[o[:10]].mean():.2f} (normal %72.92)")
print(f"  ilk yarıda en az 10: {', '.join(str(x + 1) for x in o[-10:])} → ilk yarı %{100 * a[o[-10:]].mean():.2f}, İKİNCİ yarı %{100 * b[o[-10:]].mean():.2f}")
ay = np.array([time.strftime("%Y-%m", time.gmtime(t + 10800)) for t in T]); AY = [x for x in dict.fromkeys(ay) if (ay == x).sum() > 500]
print("\n2) AY AY sabit altılı " + "-".join(map(str, SABIT)) + "\n  her birinin 35'e girme yüzdesi:")
for x in AY: print(f"  {x}  " + "  ".join(f"{s}: %{100 * ic[ay == x, s - 1].mean():.1f}" for s in SABIT))
for x in AY: satir(x, SABIT, ay == x)
s0 = calendar.timegm((2026, 12, 23, 21, 0, 0)); print("\n3) ASIL SINAV: altılı 24.12'de seçildi, sonrasını hiç görmedi"); satir("24.12 öncesi", SABIT, T < s0); satir("24.12 SONRASI", SABIT, T >= s0)
print("\n4) YÜRÜYEN SINAV: her gün sadece önceki çekilişlere bakıp en sık 6'yı seç, o gün oyna"); gun = ((T + 10800) // 86400).astype(int); K, Z = [], []
for d in dict.fromkeys(gun):
    i = np.nonzero(gun == d)[0]
    if i[0] < 8000: continue
    f = np.argsort(-ic[:i[0]].sum(0)); K.append(pos[i][:, f[:6]].max(1)); Z.append(pos[i][:, f[-6:]].max(1))
for ad, L in (("en sık 6", K), ("en seyrek 6 (ters kontrol)", Z)): k = np.concatenate(L); v = NET[k]; n = len(k); print(f"  {ad:26}{n:>7} tur · 6'sı da geldi %{100 * (k < 36).mean():5.2f} (rastgele 13.23 ±{196 * (P0 * (1 - P0) / n) ** .5:.2f}) · geri dönen {100 * v.mean():6.1f} ±{196 * v.std() / n ** .5:.0f} · büyük ikramiyesiz {100 * np.where(k > 12, v, 0).mean():5.1f}")
q = [math.comb(k - 1, 5) / math.comb(48, 6) for k in range(6, 36)]
print(f"\nRastgele 6 sayı: geri dönen {100 * sum(x * NET[k] for k, x in zip(range(6, 36), q)):.1f} · büyük ikramiyesiz (13. top ve sonrası) {100 * sum(x * NET[k] for k, x in zip(range(6, 36), q) if k > 12):.1f}. 100'ün üstü = vergiden sonra kâr.")
