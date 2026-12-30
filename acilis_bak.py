"""iddaa bültenindeki maçların AÇILIŞ (ilk kaydımız) -> ŞİMDİ oranları + NowGoal bürolarının açılış ortancası — SADECE OKUR. python3 acilis_bak.py 23:30"""
import json, os, re, sqlite3, sys, time, unicodedata, urllib.request
from datetime import datetime
from statistics import median
K = os.environ.get("K", "/root/Volkano-Sinyal/data"); s = sys.argv[1] if len(sys.argv) > 1 else "23:59"
now = float(os.environ.get("NOW", time.time())); g = (now + 10800) // 86400 * 86400 - 10800; bit = g + int(s[:2]) * 3600 + int(s[3:]) * 60
sa = lambda t: time.strftime("%d.%m %H:%M", time.gmtime(t + 10800)); f = lambda v: f"{v:.2f}" if v else "-"
ro = lambda p: sqlite3.connect(f"file:{K}/{p}?mode=ro", uri=True, timeout=60)
kel = lambda x: {w for w in re.sub("[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", str(x).lower().replace("ı", "i")).encode("ascii", "ignore").decode()).split() if len(w) > 3}
def oku(ms):                                   # [(st, sov, {ad: oran})] -> (1,X,2), 2.5 üst
    o = u = None
    for st, sov, d in ms:
        if st == 1 and all(d.get(x) for x in "102"): o = [d["1"], d["0"], d["2"]]
        if st == 101 and str(sov) == "2.5": u = d.get("üst")
    return o, u
try:
    r = urllib.request.Request("https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=0&version=0", headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    E = json.loads(urllib.request.urlopen(r, timeout=30).read())["data"]["events"]
except Exception as e: print("bülten alınamadı", str(e)[:60]); E = []
c = ro("iddaa_yuzde.db"); M = {}
for e in E:
    k = float(e.get("d") or 0); k = k / 1000 if k > 1e12 else k
    if e.get("sid") == 1 and now < k <= bit and e.get("an"): M[e["i"]] = (k, e["hn"], e["an"], oku([(m.get("st"), m.get("sov"), {str(o.get("n")).lower(): o.get("odd") for o in m.get("o", [])}) for m in e.get("m", [])]))
if not E:
    for i, h, a, k in c.execute("SELECT iid, ev, dep, ko FROM mac WHERE ko > ? AND ko <= ?", (now, bit)): M[i] = (k, h, a, (None, None))
N = []
try:
    n = ro("nowgoal.db")
    for h, a, k, oj, mj in n.execute("SELECT home, away, kickoff_utc, odds_json, market_json FROM ng_match WHERE kickoff_utc > ? AND home IS NOT NULL", (datetime.utcfromtimestamp(now).isoformat(),)):
        N.append((datetime.fromisoformat(k.replace("Z", "+00:00")).timestamp(), kel(h), kel(a), oj, mj))
except Exception as e: print("nowgoal.db:", str(e)[:60])
ni = nb = 0; Y = []
for i, (k, h, a, (o, u)) in sorted(M.items(), key=lambda z: z[1][0]):
    S = q = qu = None
    for t, js in c.execute("SELECT t, js FROM snap WHERE iid=? ORDER BY t", (i,)):          # her pazarın ilk göründüğü kayıt
        q1, q2 = oku([(x[0], x[1], {str(v[0]).lower(): v[1] for v in x[2].values()}) for x in json.loads(js).values()])
        if q1 and not q: q, S = q1, (t,)
        qu = qu or q2
        if q and qu: break
    z = f"\n{sa(k)[6:]} {h} - {a}\n   iddaa ilk " + (f"({sa(S[0])}) {' / '.join(map(f, q))} · Ü2.5 {f(qu)}" if q else "KAYIT YOK") + (f"  → şimdi {' / '.join(map(f, o))} · Ü2.5 {f(u)}" if o else ""); ni += bool(q)
    if q and o:
        d = min(range(3), key=lambda j: o[j] / q[j]); y = 100 * (1 - o[d] / q[d])
        if y >= 5: z += f"  | düşen {'1X2'[d]} %{y:.0f}"; Y.append((y, f"{h} - {a}", "1X2"[d], q[d], o[d]))
    b = [x for x in N if abs(x[0] - k) <= 900 and x[1] & kel(h) and x[2] & kel(a)] or [x for x in N if abs(x[0] - k) < 60 and (x[1] & kel(h) or x[2] & kel(a))]
    if len(b) == 1:
        try:
            of = json.loads(b[0][3]) if b[0][3] else None
            if not (of and of.get("watch")): of = (json.loads(b[0][4]) or {}).get("odds") if b[0][4] else None
            L = [x["o"][:3] for n_, x in ((of or {}).get("watch") or {}).items() if n_ != "iddaa" and x.get("o") and all(x["o"][:3])]
            if L: z += f"\n   büro açılış ortası ({len(L)} büro) " + " / ".join(f(median(x[j] for x in L)) for j in range(3)); nb += 1
        except Exception: pass
    print(z)
print(f"\n== {len(M)} maç · iddaa ilk oranı olan {ni} · büro açılışı olan {nb}")
for y, m, t, p, o in sorted(Y, reverse=True): print(f"en az %5 düşen: {m} | {t}: {p:.2f} → {o:.2f} (-%{y:.0f})")
