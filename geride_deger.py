"""30.12: iddaa/Volkano oranı, AYNI ANDA Bet365 / Pinnacle / bütün büroların ortancasına göre fazlaysa oynasaydık? SADECE OKUR.
Veri: geride2.py'nin indirdiği /root/geride/ham.db + iddaa/Volkano'ya baktığımız anlar. Maç+taraf başına ilk uygun an, tek bahis.
değer = hedef oran × ölçü büronun marjsız ihtimali − 1 (Volkano'da %12 vergi düşülmüş). geride2.py ile aynı klasörde çalışır."""
import gzip, os, sys, sqlite3
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geride2 as g
from bisect import bisect_right
from statistics import median
S = g.sonuclar(); HED = {"iddaa": (g.iddaa(), 0), "VOLKANO": (g.volkano(), g.VERGI)}
h = sqlite3.connect(f"file:{g.HAM}?mode=ro", uri=True); R = {}; nm = {}
for mid, b in h.execute("SELECT mid, b FROM h"):
    if mid not in S or not any(mid in v[0] for v in HED.values()): continue
    a, d, ko = S[mid]; r = 0 if a > d else 1 if a == d else 2
    X = g.coz(gzip.decompress(b).decode("utf-8", "replace"))
    for hd, (V, vergi) in HED.items():
        Z = [z for z in V.get(mid, []) if z[0] < ko]
        if not Z: continue
        nm[hd] = nm.get(hd, 0) + 1; gor = set(); onceki = None
        for j, (t, o) in enumerate(Z):
            P = {}
            for olcu, ad in (("Bet365", "Bet 365"), ("Pinnacle", "Pinnacle")):
                x = g.an(X[ad], t) if ad in X else None
                if x: P[olcu] = g.power(x)
            L = [x for x in (g.an(s, t) for ad, s in X.items() if not ad.lower().startswith("iddaa")) if x]
            if len(L) >= 20:
                m = [median(1 / x[i] / sum(1 / y for y in x) for x in L) for i in range(3)]; P["büro ortancası"] = [v / sum(m) for v in m]
            for olcu, p in P.items():
                for i in range(3):
                    e = ((o[i] - 1) * (1 - vergi) + 1) * p[i] - 1
                    if e > 1: continue          # %100'den fazla değer = yanlış eşleşme / ters taraf
                    for an_ad in (("ilk oran",) if j == 0 else ()) + ("her an",):
                        for esik in (0, .05, .10, .20):
                            k = (hd, olcu, an_ad, esik)
                            if e >= esik and (k, i) not in gor:
                                gor.add((k, i)); R.setdefault(k, []).append((ko, o[i], p[i], i == r))
print("maç:", nm)
for hd, (V, vergi) in HED.items():
    print(f"\n== {hd}'da oyna ({'%12 vergili' if vergi else 'vergisiz'})")
    for olcu in ("Bet365", "Pinnacle", "büro ortancası"):
        for an_ad in ("ilk oran", "her an"):
            for esik in (0, .05, .10, .20):
                L = R.get((hd, olcu, an_ad, esik), [])
                if len(L) < 10: continue
                L.sort(); y = [(x[1] - 1) * (1 - vergi) if x[3] else -1 for x in L]; n = len(y); m = sum(y) / n
                sd = (sum((v - m) ** 2 for v in y) / n) ** .5 or 1; q = n // 2
                print(f"{olcu:15} {an_ad:8} değer≥%{100*esik:2.0f}: {n:4} bahis tuttu%{100*sum(x[3] for x in L)/n:3.0f} bekl%{100*sum(x[2] for x in L)/n:3.0f} ort oran {sum(x[1] for x in L)/n:5.2f} ROI {100*m:+6.1f}% z={m/sd*n**.5:+.1f} (eski {100*sum(y[:q])/q:+.0f} / yeni {100*sum(y[q:])/(n-q):+.0f})")
print("\nGeçme şartı: ≥100 bahis, z ≥ 2, iki yarı da artı.")
