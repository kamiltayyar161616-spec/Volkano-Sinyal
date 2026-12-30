"""Bir maçın iddaa MS oranının saat saat seyri — SADECE OKUR. python3 idd_seri.py <takım adı parçası> [basket]"""
import json, os, sqlite3, sys, time
K = os.environ.get("K", "/root/Volkano-Sinyal/data"); b = "basket" in sys.argv[2:]
c = sqlite3.connect(f"file:{K}/iddaa_yuzde{'_basket' if b else ''}.db?mode=ro", uri=True); q = f"%{sys.argv[1]}%"
sa = lambda t: time.strftime("%d.%m %H:%M", time.gmtime(t + 10800))
for i, e, d, ko in c.execute("SELECT iid, ev, dep, ko FROM mac WHERE ev LIKE ? OR dep LIKE ? ORDER BY ko DESC LIMIT 3", (q, q)).fetchall():
    print(f"\n{e} - {d} · maç {sa(ko)}\nsaat         oranlar (1 / X / 2)      oynanma %"); eski = onceki = None; n = 0
    for t, js in c.execute("SELECT t, js FROM snap WHERE iid=? ORDER BY t", (i,)):
        m = next((x[2] for x in json.loads(js).values() if x[0] == (2 if b else 1)), None)
        if not m: continue
        n += 1; o = [m[k][1] for k in sorted(m)]; y = [m[k][2] for k in sorted(m)]
        if o != eski: print(sa(t), " / ".join(f"{v:.2f}" for v in o).ljust(24), " / ".join(f"{v or 0:.0f}" for v in y), f"  (önceki bakış {sa(onceki)})" if onceki else "  ilk kayıt")
        eski, onceki = o, t
    print(f"toplam {n} bakış, son bakış {sa(onceki)}" if n else "MS kaydı yok")
