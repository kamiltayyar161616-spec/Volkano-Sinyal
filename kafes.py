"""SADECE OKUR (data/hiz_olc.db). Kim önce biliyor: Volkano mu iddaa mı?  python3 /root/kafes.py
Bir taraf pazarı KAPATTIĞI an (gol tehlikesi) diğer taraf hâlâ AÇIKSA: kaç sn açık kaldı ve ardından gol geldi mi?
Volkano açık = herhangi bir maç sonu Üst bahsi açık · iddaa açık = skor+0.5 Üst açık. Ölçüm 0.5 sn aralıklı."""
import os, sqlite3, sys
from bisect import bisect_right
from collections import defaultdict
from statistics import median
c = sqlite3.connect(f"file:{os.environ.get('HIZ_DB', '/root/Volkano-Sinyal/data/hiz_olc.db')}?mode=ro", uri=True)
H, GOL = defaultdict(list), defaultdict(lambda: defaultdict(dict))
for i, kim, t, a in c.execute("SELECT iid, kim, t, acik FROM durum ORDER BY t"):
    if not H[(kim, i)] or H[(kim, i)][-1][1] != a:
        H[(kim, i)].append((t, a))
for i, top, s, t in c.execute("SELECT iid, top, src, t FROM gol"):
    GOL[i][top][s] = t
if not H:
    sys.exit("kayıt yok")
Z = [z[0] for L in H.values() for z in L]
print(f"kayıt {(max(Z)-min(Z))/3600:.1f} saat · Volkano maçı {sum(k[0] == 'volkano' for k in H)} · iddaa maçı {sum(k[0] == 'iddaa' for k in H)} · ikisi birden {sum(('iddaa', i) in H for k, i in H if k == 'volkano')}")


def an(kim, i, t):
    """t anında açık mı, bu durum ne zaman başladı / ne zaman bitti"""
    L = H.get((kim, i)) or []
    j = bisect_right(L, (t, 9)) - 1
    if j < 0:
        return None
    return L[j][1], L[j][0], L[j + 1][0] if j + 1 < len(L) else None


# golün ilk görüldüğü an (herhangi bir kaynak)
G = {i: sorted(min(s.values()) for s in T.values()) for i, T in GOL.items()}
F = [(min(s[k] for k in ("iddaa_soket", "iddaa_liste") if k in s) - s["volkano"]) for T in GOL.values() for s in T.values() if "volkano" in s and ("iddaa_soket" in s or "iddaa_liste" in s)]
F = [x for x in F if abs(x) < 300]
if F:
    print(f"\n1) SKOR: aynı {len(F)} golü iddaa Volkano'dan ortanca {median(F):+.1f} sn sonra (+) / önce (−) yazıyor · Volkano önce %{100*sum(x > 0 for x in F)/len(F):.0f}")
# golden önce kim önce kapattı
D = []
for i, T in GOL.items():
    for s in T.values():
        t = min(s.values()); K = {}
        for kim in ("volkano", "iddaa"):
            x = an(kim, i, t)
            if x and x[0] == 0 and t - x[1] <= 180:
                K[kim] = x[1]
            elif x and x[0] == 1 and x[2] and x[2] - t <= 120:
                K[kim] = x[2]
        if len(K) == 2:
            D.append(K["iddaa"] - K["volkano"])
if D:
    print(f"\n2) GOL ÖNCESİ KAPATMA: {len(D)} gol · Volkano önce kapattı %{100*sum(d > .5 for d in D)/len(D):.0f} · iddaa önce %{100*sum(d < -.5 for d in D)/len(D):.0f} · aynı anda %{100*sum(abs(d) <= .5 for d in D)/len(D):.0f} · ortanca fark {median(D):+.1f} sn (+ = Volkano önce)")
for no, a, b in ((3, "volkano", "iddaa"), (4, "iddaa", "volkano")):
    S, kap = [], 0
    for (kim, i), L in H.items():
        if kim != a or (b, i) not in H:
            continue
        for (t0, a0), (t1, a1) in zip(L, L[1:]):
            if not (a0 == 1 and a1 == 0):
                continue
            kap += 1
            x = an(b, i, t1)
            if not x or x[0] != 1:
                continue
            g = next((q for q in G.get(i, []) if -20 <= q - t1 <= 300), None)
            S.append(((x[2] - t1) if x[2] else 999, (g - t1) if g is not None else None))
    print(f"\n{no}) {a.upper()} KAPATTI, {b.upper()} HÂLÂ AÇIK: {len(S)} kez (toplam {a} kapanışı {kap})")
    if not S:
        continue
    print(f"   {b} açık kaldı        adet   2 dk içinde gol   5 dk içinde gol")
    for lo in (0, 1, 2, 3, 5, 10, 20):
        Y = [s for s in S if s[0] >= lo]
        if Y:
            print(f"   en az {lo:2} sn        {len(Y):6}   %{100*sum(s[1] is not None and s[1] <= 120 for s in Y)/len(Y):<14.0f}   %{100*sum(s[1] is not None for s in Y)/len(Y):.0f}")
print("\nNot: kapanma sebebi gol dışında korner, kart, devre arası da olabilir. Karşılaştırma: ortalama bir maçta herhangi bir 5 dakikada gol olasılığı ~%14, 2 dakikada ~%6.")
