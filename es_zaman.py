"""30.12 ZAMANI EŞİT TEST (SADECE OKUR, hiçbir şeyi değiştirmez).
Neden: 33 büro kaydı maça ~90 dk kala donuyor, Volkano 5 dk kalana kadar tazeleniyor -> eski karşılaştırmalar adil değildi.
Burada: vk_seri.db (Volkano, saatli: 's' değişim serisi + 'son' 8-12 dk kala) ve avci.db snap (Pinnacle + 1xBet, saatli).
 A) Volkano'da oyna : Volkano oranı × AYNI ANDAKİ (Volkano'dan en çok 6 dk önceki) Pinnacle marjsız ihtimali; %12 vergi.
 B) 1xBet'te oyna   : 1xBet oranı (Volkano'dan SONRAKİ ilk kayıt, en çok 10 dk) × Volkano marjsız ihtimali; vergisiz.
 C) Volkano geç kalıyor mu: Pinnacle son 60 dk'da düşürdü, Volkano hâlâ yüksek.
Maç+taraf başına tek bahis (ilk uygun an). Zamana göre ilk %60 öğrenme / son %40 sınav."""
import json, os, sqlite3, sys
from bisect import bisect_right, bisect_left
from datetime import datetime, timezone
K = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/data"
ro = lambda p: sqlite3.connect(f"file:{os.path.join(K, p)}?mode=ro", uri=True, timeout=60)


def ts(x):
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def power(o):
    q = [1 / x for x in o]; lo, hi = .5, 2.
    for _ in range(40):
        m = (lo + hi) / 2
        if sum(v ** m for v in q) > 1: lo = m
        else: hi = m
    p = [v ** ((lo + hi) / 2) for v in q]; t = sum(p)
    return [v / t for v in p]


def uc(v):
    try:
        v = json.loads(v) if isinstance(v, str) else v
        if isinstance(v, dict):
            v = v.get("1") if isinstance(v.get("1"), dict) else v
            v = v.get("") if isinstance(v.get(""), dict) else v
            v = [v.get("1"), v.get("X"), v.get("2")]
            v = [x.get("od") if isinstance(x, dict) else x for x in v]
        v = [float(x) for x in v[:3]]
        return v if len(v) == 3 and min(v) > 1 and .97 < sum(1 / x for x in v) < 1.4 else None
    except Exception:
        return None


SON = {m: (h, a, ts(ko)) for m, h, a, ko in ro("nowgoal.db").execute("SELECT mid, ft_h, ft_a, kickoff_utc FROM ng_match WHERE ft_h IS NOT NULL AND kickoff_utc IS NOT NULL")}
VK = {}
c = ro("oto_tahmin/vk_seri.db")
tb = {t for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
for t in ("s", "son"):
    if t in tb:
        for mid, at, vk in c.execute(f"SELECT mid, at, vk FROM {t}"):
            o = uc(vk)
            if o and mid in SON and ts(at) < SON[mid][2]: VK.setdefault(mid, []).append((ts(at), o))
PX = {}
for mid, at, pin, xb in ro("avci/avci.db").execute("SELECT mid, at, pin, xb FROM snap"):
    if mid in VK:
        t = ts(at)
        if t < SON[mid][2]: PX.setdefault(mid, []).append((t, pin, xb))
print(f"Volkano serisi olan sonuçlu maç {len(VK)} · Pinnacle/1xBet serisi de olan {len(PX)}")
A, B, C = [], [], []
for mid, P in PX.items():
    P.sort(key=lambda z: z[0]); T = [z[0] for z in P]; h, a, ko = SON[mid]; r = 0 if h > a else 1 if h == a else 2
    for t, o in sorted(VK[mid]):
        i = bisect_right(T, t) - 1
        if i >= 0 and t - T[i] <= 360:
            pin = uc(P[i][1])
            if pin:
                p = power(pin); j0 = bisect_left(T, t - 3600); eski = uc(P[j0][1]) if j0 < i else None
                for s in range(3):
                    A.append((ko, mid, s, o[s], p[s], s == r, (ko - t) / 60))
                    if eski: C.append((ko, mid, s, o[s], p[s], s == r, pin[s] / eski[s] - 1))
        i = bisect_right(T, t)
        if i < len(T) and T[i] - t <= 600:
            x = uc(P[i][2]); q = power(o)
            if x:
                for s in range(3): B.append((ko, mid, s, x[s], q[s], s == r, (ko - t) / 60))
if not A: sys.exit("eş zamanlı kayıt bulunamadı")
KES = sorted(z[0] for z in A)[int(len(A) * .6)]


def satir(ad, L, vergi):
    g, U = set(), []
    for z in L:
        if (z[1], z[2]) not in g: g.add((z[1], z[2])); U.append(z)
    y = []
    for f in (lambda z: z[0] < KES, lambda z: z[0] >= KES):
        X = [z for z in U if f(z)]; n = len(X)
        if n < 15: y.append(f"n={n:4}  -".ljust(46)); continue
        R = [(z[3] - 1) * (1 - vergi) if z[5] else -1 for z in X]; m = sum(R) / n; sd = (sum((v - m) ** 2 for v in R) / n) ** .5 or 1
        y.append(f"n={n:4} tuttu %{100*sum(z[5] for z in X)/n:3.0f}/bekl %{100*sum(z[4] for z in X)/n:3.0f} ROI {100*m:+6.1f}% t={m/sd*n**.5:+.1f}".ljust(46))
    print(f"  {ad:34} {y[0]} | {y[1]}")


def tablo(bas, L, vergi):
    print(f"\n== {bas}   (ÖĞRENME | SINAV)")
    for e in (-9, 0, .03, .06, .10, .15):
        satir("hepsi" if e == -9 else f"değer ≥ %{100*e:.0f}", [z for z in L if e <= z[3] * z[4] - 1 < .6 or e == -9], vergi)
    for e in (.03, .06):
        satir(f"değer ≥ %{100*e:.0f}, oran < 3.50", [z for z in L if e <= z[3] * z[4] - 1 < .6 and z[3] < 3.5], vergi)
        satir(f"değer ≥ %{100*e:.0f}, maça ≤ 60 dk", [z for z in L if e <= z[3] * z[4] - 1 < .6 and z[6] <= 60], vergi)


tablo("A) VOLKANO'da oyna · ölçü eş zamanlı Pinnacle · %12 vergili", A, .12)
tablo("B) 1xBET'te oyna · ölçü Volkano · vergisiz", B, 0)
print("\n== C) Pinnacle son 60 dk'da düşürdü -> Volkano oranı, vergili   (ÖĞRENME | SINAV)")
for d in (.03, .06, .10, .20):
    satir(f"düşüş ≥ %{100*d:.0f}", [z for z in C if z[6] <= -d], .12)
    satir(f"düşüş ≥ %{100*d:.0f} ve değer ≥ 0", [z for z in C if z[6] <= -d and z[3] * z[4] >= 1], .12)
print("\nGeçme şartı: SINAV sütununda da + ve t ≥ 2. 'bekl' = ölçü büronun beklediği.")
