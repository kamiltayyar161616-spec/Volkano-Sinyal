"""09.12 — Para yığılan maçlar ne oldu? (sadece okur)
Kapanış = maç başlamadan önceki son Betfair okuması. Para payı ihtimalden 25+ puan fazla olan taraf = yığılma.
💥 PATLADI = yığılan taraf kaybetti · ✅ = tuttu
Kullanım: python3 arb_dun.py            (dün, TR saati)
          python3 arb_dun.py 08.12      (belirli gün)
          python3 arb_dun.py hepsi      (snap'te kalan bütün günler, son 3 gün)
"""
import json
import sqlite3
import sys
from datetime import datetime, timedelta

import arb_para as A

ARG = sys.argv[1] if len(sys.argv) > 1 else None
if ARG == "hepsi":
    GUN = None
elif ARG:
    GUN = ARG
else:
    GUN = (datetime.now(A.TR) - timedelta(days=1)).strftime("%d.%m")

c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
K = c.execute("""SELECT s.mid, s.pazar, s.ko, s.lig, s.ev, s.dep, s.oran, s.para, o.h, o.a FROM sonuc o JOIN snap s ON s.mid = o.mid
                 WHERE s.t = (SELECT MAX(t) FROM snap x WHERE x.mid = o.mid AND x.t <= CAST(strftime('%s', s.ko) AS INTEGER) + 120)""").fetchall()
c.close()

L = []
for mid, pz, ko, lig, ev, dep, oj, pj, h, a in K:
    k = A._ko(ko)
    gun = k.astimezone(A.TR).strftime("%d.%m") if k else "?"
    if GUN and gun != GUN:
        continue
    top, RR = A.analiz({"oran": json.loads(oj), "para": json.loads(pj)})
    if top < A.MIN_HACIM:
        continue
    z = max(RR, key=lambda z: z["fark"])
    if z["fark"] < A.MIN_FARK:
        continue
    ok = A.kazandi(pz, z["sec"], h, a)
    if ok is None:
        continue
    L.append({"saat": k.astimezone(A.TR).strftime("%d.%m %H:%M") if k else "?", "mac": f"{ev} - {dep}", "lig": lig, "pz": A.PAZAR_AD.get(pz, pz),
              "pzk": pz, "sec": z["sec"], "oran": z["oran"], "ih": z["ihtimal"], "pay": z["pay"], "fark": z["fark"], "top": top,
              "para": top * z["pay"], "skor": f"{h}-{a}", "ok": ok})

L.sort(key=lambda x: x["saat"])
print(f"\n=== PARA YIĞILAN MAÇLAR · {GUN or 'son 3 gün'} · {len(L)} pazar (fark 25+ puan, pazar 1.000 €+) ===")
for x in L:
    print(f"{'✅' if x['ok'] else '💥'} {x['saat']} {x['mac'][:38]:<38} {x['pz']:<12} {str(x['sec']).upper():<5} @{x['oran']:<5} "
          f"para %{round(100 * x['pay'])} / ihtimal %{round(100 * x['ih'])} · {x['para']:,.0f} € → {x['skor']}")

def satir(ad, X):
    if not X:
        return
    p = sum(1 for x in X if not x["ok"])
    bek = sum(1 - x["ih"] for x in X)
    print(f"  {ad:<28} {len(X):>4} · 💥 patladı {p:>3} (%{round(100 * p / len(X))}) · beklenen patlama %{round(100 * bek / len(X))}")

print("\n--- ÖZET ---")
satir("Hepsi", L)
for pz in ("1x2", "au15", "au25", "au35"):
    satir(A.PAZAR_AD[pz], [x for x in L if x["pzk"] == pz])
satir("fark 25-40", [x for x in L if x["fark"] < 0.40])
satir("fark 40+", [x for x in L if x["fark"] >= 0.40])
satir("yığılan para < 10.000 €", [x for x in L if x["para"] < 10000])
satir("yığılan para 10.000 €+", [x for x in L if x["para"] >= 10000])
satir("favori (oran < 2)", [x for x in L if x["oran"] < 2])
satir("sürpriz tarafı (oran 2+)", [x for x in L if x["oran"] >= 2])
print("beklenen patlama = Betfair oranına göre o tarafın kaybetme ihtimali. Gerçek > beklenen ise yığılan taraf normalden çok patlıyor.")
