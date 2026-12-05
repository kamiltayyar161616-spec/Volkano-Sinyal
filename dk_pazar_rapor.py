"""06.12: 3+ Üst sinyalinde kaydedilen iddaa DAKİKA pazarları (SADECE OKUR).
python3 dk_pazar_rapor.py        -> her sinyal: kayıt anları, dakika pazarları, açık/askıda, oranlar
python3 dk_pazar_rapor.py ad     -> ilk kayıtlardaki BÜTÜN pazar adları (st -> ad), yapıyı öğrenmek için"""
import sys, json
from datetime import datetime, timezone, timedelta
import ucuz_bot as U

TR = timezone(timedelta(hours=3))
c = U.db()
R = c.execute("SELECT iid, g1, g2, t, dk, sira, mac, lig, m FROM dakpazar ORDER BY iid, g1, g2, t").fetchall()
print(f"{len(R)} kayıt · {len({(r[0], r[1], r[2]) for r in R})} sinyal")
if len(sys.argv) > 1 and sys.argv[1] == "ad":
    A = {}
    for r in R:
        if r[5] == 0:
            for m in json.loads(r[8]):
                A.setdefault(m["st"], (m["ad"], m.get("sov"), list(m["o"])[:6], m.get("x")))
    for st, (ad, sov, o, x) in sorted(A.items(), key=lambda z: int(z[0]) if z[0].isdigit() else 0):
        print(f"st {st:>5} · {ad} · sov {sov} · seçenek {o} · ek {x}")
    sys.exit()
son = None
for iid, g1, g2, t, dk, sira, mac, lig, m in R:
    if (iid, g1, g2) != son:
        print(f"\n== {mac} ({lig}) · {g1}-{g2} · sinyal {dk:.0f}'")
        son = (iid, g1, g2)
    D = [x for x in json.loads(m) if x["ad"] is None or any(k in str(x["ad"]).lower() for k in ("dk", "aral", "dakika"))]
    print(f"  {datetime.fromtimestamp(t, TR):%H:%M:%S} {dk:>4.0f}' #{sira}: " +
          " | ".join(f"{x['ad'] or 'st' + x['st']}{' ' + str(x['sov']) if x.get('sov') not in (None, '', 0) else ''}"
                     f"{'' if x['s'] == 1 else ' [KAPALI]'} " + " ".join(f"{k}@{v}" for k, v in x["o"].items()) for x in D))
