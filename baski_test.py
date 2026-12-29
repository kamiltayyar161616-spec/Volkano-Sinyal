"""30.12 (SADECE OKUR) 3+ SİNYALDE CANLI BASKI İŞE YARIYOR MU?
baski.py 'analiz' golden HEMEN önceki istatistiğe bakıyor (sinyal anında bilinmeyen bilgi). Burada sadece O AN bilinen veri kullanılır:
 A) sinyal anındaki ilk istatistik (dakika başına) -> maç sonuna kadar +1 / +2 gol
 B) sinyalden 5 dk sonra hâlâ gol yoksa: o 5 dakikadaki baskı -> kalan sürede +1 gol
İlk 90 sn'de gol gelen sinyaller çıkarılır (Volkano almıyor). 'beklenen' = aynı dakika bandındaki ortalama (dakika etkisi arındırılır).
Her ölçü üçe bölünür (düşük/orta/yüksek); fark ayrıca eski/yeni yarıda ve karıştırma testiyle (şans payı) sınanır."""
import json, random, sqlite3, sys
from collections import defaultdict
K = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/data/"
ro = lambda p: sqlite3.connect(f"file:{K}{p}?mode=ro", uri=True, timeout=30)
c = ro("baski.db"); SN = defaultdict(list)
for r in c.execute("SELECT iid, t, dk, g1, g2, ev, dep, xev, xdep, rc FROM snap ORDER BY t"): SN[r[0]].append(r[1:])
FT = {i: h + a for i, h, a in ro("ucuz_bot.db").execute("SELECT iid, MAX(h), MAX(a) FROM iz WHERE h IS NOT NULL GROUP BY iid")}
OLC = (("tatak", "tehlikeli atak"), ("atak", "atak"), ("sut", "toplam şut"), ("isabetli", "isabetli şut"), ("korner", "korner"), ("xg", "gol beklentisi (xG)"))


def st(x):
    """iki takım toplamı {ölçü: değer}; iddaa/1xBet/LiveScore, yoksa 1xBet sütunu"""
    o = {}
    for a, b in ((x[4], x[5]), (x[6], x[7])):
        try: a, b = json.loads(a or "null"), json.loads(b or "null")
        except ValueError: continue
        if a and b:
            for k, _ in OLC:
                if k not in o and k in a and k in b:
                    try: o[k] = float(a[k]) + float(b[k])
                    except (TypeError, ValueError): pass
    return o


bant = lambda d: 0 if d < 31 else 1 if d < 46 else 2 if d < 61 else 3 if d < 76 else 4
A, BB = [], []; say = defaultdict(int)
for iid, g1, g2, ts, dk in c.execute("SELECT iid, g1, g2, ts, dk FROM sinyal ORDER BY ts"):
    say["sinyal"] += 1; g = g1 + g2; L = SN.get(iid, [])
    if iid not in FT or FT[iid] < g: say["sonuç yok"] += 1; continue
    gol = next((x[0] - ts for x in L if x[0] >= ts and x[2] + x[3] > g), None)
    if gol is not None and gol <= 90: say["ilk 90 sn gol"] += 1; continue
    x = next((x for x in L if ts - 90 <= x[0] <= ts + 120 and x[2] + x[3] == g and st(x)), None)
    if not x: say["istatistik yok"] += 1; continue
    s = st(x); d = max(5., x[1] or dk or 5.)
    A.append({"t": ts, "b": bant(dk or 0), "y1": FT[iid] - g >= 1, "y2": FT[iid] - g >= 2, **{k: v / d for k, v in s.items()}})
    z = next((z for z in L if 240 <= z[0] - x[0] <= 420 and st(z)), None)
    if z and z[2] + z[3] == g and (z[1] or 0) - (x[1] or 0) >= 2:
        q = st(z); BB.append({"t": ts, "b": bant(z[1]), "y1": FT[iid] - g >= 1, "y2": FT[iid] - g >= 2, **{k: q[k] - s[k] for k in q if k in s}})
print("özet:", dict(say), f"· A için kullanılabilir {len(A)} · B için {len(BB)}")
print("dakika bandı A:", {n: f"{len(v)} sinyal +1 %{100*sum(z['y1'] for z in v)/len(v):.0f} +2 %{100*sum(z['y2'] for z in v)/len(v):.0f}" for i, n in enumerate(("0-30", "31-45", "46-60", "61-75", "76+")) for v in [[z for z in A if z["b"] == i]] if v})
random.seed(7); nt = 0


def test(X, y, bas):
    global nt
    print(f"\n== {bas}\n   {'ölçü':20} {'n':>4}  düşük / orta / yüksek (tuttu %)   yüksek−düşük*  eski / yeni yarı   şans payı")
    P = {b: sum(z[y] for z in X if z["b"] == b) / max(1, sum(z["b"] == b for z in X)) for b in range(5)}
    for k, ad in OLC:
        V = sorted((z for z in X if k in z), key=lambda z: z[k]); n = len(V)
        if n < 45: print(f"   {ad:20} {n:4}  veri az"); continue
        nt += 1; u = n // 3; R = [(z["y"] if "y" in z else z[y]) - P[z["b"]] for z in V]
        f = lambda r, I=None: (lambda a, b: (sum(b) / len(b) - sum(a) / len(a)) if a and b else 0)([r[i] for i in range(u) if I is None or i in I], [r[i] for i in range(n - u, n) if I is None or i in I])
        m = sorted(z["t"] for z in V)[n // 2]; E = {i for i in range(n) if V[i]["t"] < m}; Y = set(range(n)) - E; d = f(R); q = R[:]; s = 0
        for _ in range(2000): random.shuffle(q); s += abs(f(q)) >= abs(d)
        t = lambda a: 100 * sum(z[y] for z in a) / len(a)
        print(f"   {ad:20} {n:4}  %{t(V[:u]):3.0f} / %{t(V[u:n-u]):3.0f} / %{t(V[n-u:]):3.0f}  (sınır {V[u][k]:.2f} – {V[n-u][k]:.2f})   {100*d:+4.0f} puan   {100*f(R, E):+4.0f} / {100*f(R, Y):+4.0f}   %{100*s/2000:.0f}" + ("  <<" if s / 2000 < .05 and f(R, E) * f(R, Y) > 0 else ""))


test(A, "y1", "A) SİNYAL ANINDA BASKI -> +1 GOL"); test(A, "y2", "A) SİNYAL ANINDA BASKI -> +2 GOL (botun oynadığı)")
test(BB, "y1", "B) 5 DK SONRA HÂLÂ GOL YOK, SON 5 DK BASKISI -> +1 GOL"); test(BB, "y2", "B) aynı -> +2 GOL")
print(f"\n* dakika etkisi arındırılmış. '<<' = şans payı %5 altı VE iki yarıda aynı yön. {nt} test yapıldı; şansla da ~{nt*.05:.0f} tanesi %5 altına düşebilir.")
