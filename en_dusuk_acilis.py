"""30.12: iddaa, NowGoal'daki BÜTÜN bürolar içinde en düşük AÇILIŞ oranını verdiğinde ne oluyor? (herkesin ilk oranı; Volkano da ilk kaydımız) SADECE OKUR (ham.db, geride2.py klasöründe).
iddaa: kendi kaydımız varsa maç öncesi son oranı, yoksa NowGoal'daki iddaa. Diğer bürolar aynı andaki oran. beklenen = büroların marjsız ortancası."""
import gzip, os, re, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geride2 as g
from statistics import median
S = g.sonuclar(); I = g.iddaa(); V = g.volkano(); T = {"iddaa": [], "nesine": []}; ADL = set(); nm = {"iddaa": 0, "nesine": 0}; uc = 0; kendi = 0
for mid, b in sqlite3.connect(f"file:{g.HAM}?mode=ro", uri=True).execute("SELECT mid, b FROM h"):
    if mid not in S: continue
    a, d, ko = S[mid]; r = 0 if a > d else 1 if a == d else 2; X = g.coz(gzip.decompress(b).decode("utf-8", "replace"))
    TR = [x for x in X if re.search("iddaa|nesine|misli|bilyoner|tuttur|oley", x.lower())]; ADL |= set(TR)
    for hd in ("iddaa", "nesine"):
        z = [q for q in I.get(mid, []) if q[0] < ko] if hd == "iddaa" else []
        if z: t, o = z[0]; kendi += 1
        else:
            ad = next((x for x in TR if hd in x.lower()), None); o = X[ad][1][0] if ad and X[ad][0][0] < ko else None
        if not o: continue
        D = [x for x in (s[1][0] for k, s in X.items() if k not in TR and s[0][0] < ko) if x and sum(1 / q for q in x) < 1.3]
        if len(D) < 30: continue
        nm[hd] += 1; p = [median(1 / x[i] / sum(1 / q for q in x) for x in D) for i in range(3)]; p = [q / sum(p) for q in p]
        vk = [q for q in V.get(mid, []) if q[0] < ko]; vk = vk[0][1] if vk else None; n = 0
        for i in range(3):
            L = sorted(x[i] for x in D)
            if o[i] < L[0]: n += 1
            T[hd].append((ko, mid, i, o[i], L[0], p[i], r == i, vk[i] if vk else None, median(L)))
        uc += n == 3
print("Türk siteleri NowGoal'da:", sorted(ADL) or "yok", "· maç:", nm, "· kendi iddaa kaydımız:", kendi, "· üç seçenekte de en düşük maç:", uc)
def sat(ad, L):
    n = len(L)
    if n < 10: print(f"{ad:22} n={n}"); return
    w = sum(x[6] for x in L); e = sum(x[5] for x in L); z = (w - e) / (sum(x[5] * (1 - x[5]) for x in L) or 1) ** .5
    vk = [x for x in L if x[7]]; R = 100 * sum((x[7] - 1) * .88 if x[6] else -1 for x in vk) / max(len(vk), 1)
    print(f"{ad:22} maç {len({x[1] for x in L}):4} seçenek {n:4} tuttu %{100*w/n:4.1f} beklenen %{100*e/n:4.1f} z{z:+.1f} | iddaa'da {100*sum(x[3]-1 if x[6] else -1 for x in L)/n:+.0f}% | Volkano vergili {R:+.0f}% (n {len(vk)})")
for hd, A in T.items():
    if not A: continue
    print(f"\n== {hd} AÇILIŞI bütün bürolardan DÜŞÜK")
    E = [x for x in A if x[3] < x[4]]; sat("hepsi", E)
    for i in range(3): sat("  " + "1X2"[i], [x for x in E if x[2] == i])
    for lo, hi in ((1, 1.5), (1.5, 2), (2, 3), (3, 5), (5, 999)): sat(f"  oran {lo}-{hi}", [x for x in E if lo <= x[8] < hi])
    for f in (.03, .05, .10): sat(f"  en az %{100*f:.0f} düşük", [x for x in E if x[3] <= x[4] * (1 - f)])
    sat("  1, en az %5 düşük", [x for x in E if x[2] == 0 and x[3] <= x[4] * .95])
