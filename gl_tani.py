"""Goaloo eşleşme tanısı — SADECE OKUR: biten basket maçlarımız vs Goaloo listesi (lig dağılımı + en yakın adaylar)"""
import sys, sqlite3, time
from collections import Counter
sys.path.insert(0, "/root/Volkano-Sinyal"); import basket_bot as B
B.GL["t"] = 0; M = B.gl_liste()
print("Goaloo lig dağılımı:", Counter(m["lig"] for m in M).most_common(25))
c = sqlite3.connect("/root/Volkano-Sinyal/data/basket.db")
R = c.execute("SELECT DISTINCT o.iid, o.mac, o.lig, o.ilk_t, o.se, o.sd FROM olay o JOIN sinyal s ON s.iid=o.iid WHERE o.bitti=1 AND o.son_t > ? ORDER BY o.ilk_t", (time.time() - 30 * 3600,)).fetchall()
print("\nbiten (sinyalli) maç:", len(R))
for iid, mac, lig, ilk, se, sd in R[:25]:
    ev, _, dep = mac.partition(" - ")
    A = sorted(((B._benz(ev, m["ev"]) + B._benz(dep, m["dep"]), m) for m in M), key=lambda x: -x[0])[:1]
    s, m = A[0] if A else (0, {})
    print(f"{mac[:34]:<34} | {lig[:22]:<22} | ilk {time.strftime('%H:%M', time.localtime(ilk))} skor {se}-{sd} || en yakın {s:.2f}: {m.get('ev','')[:18]} - {m.get('dep','')[:18]} {m.get('lig','')} ko {time.strftime('%H:%M', time.localtime(m.get('ko', 0)))} st {m.get('st')} {m.get('h')}-{m.get('a')}")
