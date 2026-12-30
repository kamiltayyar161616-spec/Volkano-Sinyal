"""Tek maçta iddaa kimden geride kaldı? SADECE OKUR. python3 geride_mac.py <takım> [<takım> ...]   (geride2.py ile aynı klasörde)
Taraf: iddaa'da en çok düşen taraf. Karşılaştırma başlangıcı: iddaa'nın ilk kaydı (o an açık olmayan büro sayılmaz)."""
import gzip, os, sqlite3, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geride2 as g
from statistics import median
sa = lambda t: time.strftime("%d.%m %H:%M", time.gmtime(t + 10800))
I = g.iddaa(); c = g.ro("nowgoal.db")
for q in sys.argv[1:]:
    M = [r for r in c.execute("SELECT mid, home, away, kickoff_utc FROM ng_match WHERE home LIKE ? OR away LIKE ? ORDER BY kickoff_utc DESC", (f"%{q}%",) * 2) if r[0] in I]
    if not M: print(f"\n{q}: NowGoal'da eşi bulunamadı"); continue
    mid, ev, dep, k = M[0]; ko = g.ts(k); Z = [z for z in I[mid] if z[0] < ko]; t0 = Z[0][0]
    s = min(range(3), key=lambda i: Z[-1][1][i] / Z[0][1][i])
    try: b = gzip.decompress(sqlite3.connect(f"file:{g.HAM}?mode=ro", uri=True).execute("SELECT b FROM h WHERE mid=?", (mid,)).fetchone()[0])
    except Exception:
        r = urllib.request.Request(g.adres().format(mid=mid), headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36", "Referer": "https://www.nowgoal.net/"})
        b = urllib.request.urlopen(r, timeout=25).read(); b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
    X = {a: x for a, x in g.coz(b.decode("utf-8", "replace")).items() if not a.lower().startswith("iddaa") and g.an(x, t0)}
    print(f"\n##### {ev} - {dep} · {sa(ko)} · taraf {'1X2'[s]} · {len(X)} büro · iddaa ilk kayıt {sa(t0)}")
    if not X: continue
    f = lambda a, t: (lambda o: f"{o[s]:.2f}" if o else "-")(g.an(X[a], t) if a in X else None)
    print("saat         iddaa  Bet365 Pinnac 1xBet  Sbobet ortanca"); e = None
    for i, (t, o) in enumerate(Z):
        if o[s] != e: print(sa(t), f"{o[s]:6.2f}", *(f"{f(a, t):>6}" for a in ("Bet 365", "Pinnacle", "1xBet", "Sbobet")), f"{median(g.an(x, t)[s] for x in X.values()):7.2f}")
        e = o[s]
    def ilk(T, O, bas, d): return next((t for t, o in zip(T, O) if t > t0 and t < ko and o[s] <= bas * (1 - d)), None)
    for d in (.05, .10, .25, .40):
        n = ilk([z[0] for z in Z], [z[1] for z in Z], Z[0][1][s], d)
        if not n: continue
        on = max((z[0] for z in Z if z[0] < n), default=t0)
        L = sorted((t, a) for a, x in X.items() if (t := ilk(*x, g.an(x, t0)[s], d)))
        once = [z for z in L if z[0] <= on]
        print(f"%{100*d:.0f} düşen: iddaa {sa(on)[6:]}-{sa(n)} arası · iddaa'dan kesin ÖNCE {len(once)} büro, düşüren toplam {len(L)}/{len(X)}" + (" · ilkler: " + ", ".join(f"{a} {sa(t)}" for t, a in L[:8]) if L else ""))
