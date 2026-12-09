"""İddaa Sinyal bekleyen sonuçlar teşhisi — SADECE OKUR. Goaloo listesi ne kadar geriye gidiyor, bekleyen her sinyal için iddaa/Goaloo ne diyor."""
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone

import iddaa_ani as IA
import iddaa_skor

TR = timezone(timedelta(hours=3))
L = IA.goaloo_liste()
if L:
    bts = sorted(x[2] for x in L)
    print(f"Goaloo listesi: {len(L)} maç · başlama aralığı {datetime.fromtimestamp(bts[0], TR):%d.%m %H:%M} → {datetime.fromtimestamp(bts[-1], TR):%d.%m %H:%M}"
          f" · biten {sum(1 for x in L if x[3] == -1)}")
else:
    print("Goaloo listesi BOŞ (erişim yok?)")
c = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'iddaa_sinyal.db')}?mode=ro", uri=True)
for key, iid, mac, t, dk, g1, g2 in c.execute("SELECT key, iid, mac, t, dk, g1, g2 FROM s WHERE kaz IS NULL AND t < ? ORDER BY t DESC LIMIT 12",
                                               (int(time.time()) - 5400,)):
    bas = t - 60 * ((dk or 0) + (15 if (dk or 0) > 45 else 0))
    try:
        r1 = iddaa_skor.sonuc(iid)
    except Exception as e:
        r1 = f"hata {e}"
    r2 = IA.goaloo_sonuc(mac, bas)
    import iddaa_sinyal
    r3 = iddaa_sinyal.ng_sonuc(mac, bas)
    ev, _, dep = (mac or "").partition(" - ")
    e, d = IA._norm(ev), IA._norm(dep)
    ad = [x for x in L if (e & x[0]) and (d & x[1])]
    print(f"\n{datetime.fromtimestamp(t, TR):%d.%m %H:%M} {mac} · sinyal {g1}-{g2}\n   iddaa: {r1} · Goaloo: {r2} · NowGoal: {r3}"
          f"\n   Goaloo'da ad eşleşen aday: {[(sorted(x[0]), sorted(x[1]), datetime.fromtimestamp(x[2], TR).strftime('%d.%m %H:%M'), x[3], f'{x[4]}-{x[5]}') for x in ad[:3]]}"
          f" · iddaa tok {sorted(e)} / {sorted(d)} · ek {IA._ek2(ev) | IA._ek2(dep)}")
