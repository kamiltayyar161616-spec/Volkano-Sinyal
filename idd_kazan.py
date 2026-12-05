"""iddaa ANİ — kazanan tarafı bulmak için (SADECE OKUR). Düşen seçenek ve TERS kupon, özellik özellik isabet.
python3 idd_kazan.py [onu|canli]   ->   ekran özeti + static/idd_kazan_<tur>.txt (tam liste)"""
import os, sqlite3, sys
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
from iddaa_ani import _haric

tur = sys.argv[1] if len(sys.argv) > 1 else "onu"
TR = timezone(timedelta(hours=3))
c = sqlite3.connect(f"file:{os.path.join(KOK, 'data', 'iddaa_ani.db')}?mode=ro", uri=True)
X = []
for sid, mac, lig, t, dk, bas, n, h, a, pz, sov, sec, once, oran, dus, kaz in c.execute(
        """SELECT s.id, s.mac, s.lig, s.t, s.dk, s.bas, s.n, s.h, s.a, d.pazar, d.sov, d.sec, d.once, d.oran, d.dus, d.kaz
           FROM dusen d JOIN sinyal s ON s.id=d.sid WHERE s.tur=? AND d.kaz IS NOT NULL""", (tur,)):
    if _haric(pz) or not oran or oran <= 1:
        continue
    X.append({"sid": sid, "mac": mac, "lig": lig or "", "t": t, "dk": dk, "kalan": (bas - t) / 3600 if bas else None, "n": n,
              "son": f"{h}-{a}", "pz": pz, "sov": sov or "", "sec": sec, "once": once, "oran": oran, "dus": dus or 0, "kaz": kaz})
T = []
for sid, pz, sov, sec, oran, kaz, kay, dk, bas, st in c.execute(
        """SELECT t.sid, t.pazar, t.sov, t.sec, t.oran, t.kaz, t.kaynak, s.dk, s.bas, s.t FROM ters t JOIN sinyal s ON s.id=t.sid
           WHERE t.tur=? AND t.kaz IS NOT NULL""", (tur,)):
    T.append({"pz": pz, "sec": sec, "oran": oran, "kaz": kaz, "dk": dk, "kalan": (bas - st) / 3600 if bas else None})


def oz(ad, Y):
    if len(Y) < 5:
        return None
    w = sum(y["kaz"] for y in Y); ima = sum(1 / y["oran"] for y in Y) / len(Y)
    roi = 100 * sum((y["oran"] - 1) if y["kaz"] else -1 for y in Y) / len(Y)
    return f"{ad:30} {len(Y):5}  tuttu %{100 * w / len(Y):3.0f}  ima %{100 * ima:3.0f}  fark {100 * (w / len(Y) - ima):+4.0f}  ROI {roi:+5.0f}%"


def grup(Y, ters=False):
    G = [("HEPSİ", lambda y: True)]
    if not ters:
        G += [(f"düşüş {a}-{b}%", lambda y, a=a, b=b: a / 100 <= y["dus"] < b / 100) for a, b in ((5, 8), (8, 12), (12, 20), (20, 99))]
        G += [(f"sinyalde {a}-{b} seçenek", lambda y, a=a, b=b: a <= y["n"] <= b) for a, b in ((3, 3), (4, 5), (6, 10), (11, 999))]
    G += [(f"oran {a}-{b}", lambda y, a=a, b=b: a <= y["oran"] < b) for a, b in ((1, 1.3), (1.3, 1.6), (1.6, 2), (2, 3), (3, 5), (5, 999))]
    if tur == "onu":
        G += [(f"maça {a}-{b} sa", lambda y, a=a, b=b: y["kalan"] is not None and a <= y["kalan"] < b) for a, b in ((0, 1), (1, 3), (3, 6), (6, 12), (12, 30))]
    else:
        G += [(f"dk {a}-{b}", lambda y, a=a, b=b: y["dk"] is not None and a <= y["dk"] < b) for a, b in ((0, 30), (30, 46), (46, 61), (61, 76), (76, 200))]
    out = [o for o in (oz(ad, [y for y in Y if f(y)]) for ad, f in G) if o]
    PZ = {}
    for y in Y:
        PZ.setdefault(f"{y['pz']} {y['sec'] if y['pz'] in ('MS', 'İY', 'KG', 'Tek/Çift', 'Çifte Şans', '2Y') or 'Alt/Üst' in y['pz'] else ''}".strip(), []).append(y)
    out += ["  -- pazar / seçenek"] + [o for o in (oz(k[:30], v) for k, v in sorted(PZ.items(), key=lambda z: -len(z[1]))) if o]
    return out


L = [f"== iddaa ANİ {tur} · DÜŞEN seçenek (düşeni oynasan) · {len(X)} biten"] + grup(X)
L += ["", f"== iddaa ANİ {tur} · TERS kupon (tersini oynasan) · {len(T)} biten"] + grup(T, ters=True)
L += ["", "fark = gerçek isabet − oranın ima ettiği isabet (artı = oranından çok tutuyor) · ROI = iddaa oranıyla 1 birim"]
os.makedirs(os.path.join(KOK, "static"), exist_ok=True)
tam = L + ["", "== TÜM BİTEN DÜŞEN SEÇENEKLER"] + [
    f"{'✓' if y['kaz'] else '✗'} {datetime.fromtimestamp(y['t'], TR).strftime('%d.%m %H:%M')} {y['mac'][:34]:34} {y['pz'][:16]:16} {y['sov']:4} {y['sec']:8} "
    f"{y['once']:6.2f}→{y['oran']:5.2f} -%{100 * y['dus']:2.0f} · " + (f"{y['dk']:.0f}' " if y['dk'] is not None else f"maça {y['kalan'] or 0:4.1f} sa ") + f"· son {y['son']}"
    for y in sorted(X, key=lambda y: (-y["kaz"], -y["dus"]))]
open(os.path.join(KOK, "static", f"idd_kazan_{tur}.txt"), "w").write("\n".join(tam))
print("\n".join(L)); print(f"\nTam liste: http://178.104.193.71:8080/static/idd_kazan_{tur}.txt")
