"""PİN ANİ — kazanan tarafı bulmak için (SADECE OKUR). Çıktı: ekrana özet + static/pin_kazan.txt (tam liste).
python3 pin_kazan.py [onu|canli]
Her özellik için İSABET (tuttu / biten) — iddaa oranı yok, sadece hangi taraf kazanıyor."""
import os, sqlite3, sys
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
tur = sys.argv[1] if len(sys.argv) > 1 else "onu"
TR = timezone(timedelta(hours=3))
c = sqlite3.connect(os.path.join(KOK, "data", "pin_ani.db"))
R = c.execute("""SELECT s.id, s.mac, s.lig, s.t, s.bas, s.n, s.h, s.a, s.ih, s.ia, d.pazar, d.ad, d.tip, d.sec, d.per, d.once, d.oran, d.dus, d.ret, d.kapanis
                 FROM dusen d JOIN sinyal s ON s.id=d.sid WHERE s.tur=? AND s.h IS NOT NULL AND d.ret IS NOT NULL AND ABS(d.ret-1) > 1e-9
                 ORDER BY s.t""", (tur,)).fetchall()
X = []
for (sid, mac, lig, t, bas, n, h, a, ih, ia, pz, ad, tip, sec, per, once, oran, dus, ret, kap) in R:
    X.append({"sid": sid, "mac": mac, "lig": lig, "t": t, "kalan": (bas - t) / 3600 if bas else None, "n": n, "son": f"{h}-{a}",
              "pz": pz, "ad": ad, "tip": tip, "sec": sec, "per": per, "once": once, "oran": oran, "dus": dus or 0, "kaz": ret > 1,
              "kap": kap, "devam": (kap < oran * 0.995) if kap else None})


def oz(ad, Y):
    if len(Y) < 3:
        return None
    w = sum(y["kaz"] for y in Y)
    ima = sum(1 / y["oran"] for y in Y) / len(Y)
    return f"{ad:34} {len(Y):4}  tuttu {w:4}  %{100 * w / len(Y):3.0f}  (oran ima %{100 * ima:3.0f}, fark {100 * (w / len(Y) - ima):+4.0f})"


G = [("HEPSİ", lambda y: True)]
G += [(f"düşüş {a}-{b}%", lambda y, a=a, b=b: a / 100 <= y["dus"] < b / 100) for a, b in ((5, 8), (8, 12), (12, 20), (20, 99))]
G += [(f"oran {a}-{b}", lambda y, a=a, b=b: a <= y["oran"] < b) for a, b in ((1, 1.5), (1.5, 2), (2, 3), (3, 5), (5, 99))]
if tur == "onu":
    G += [(f"maça {a}-{b} sa", lambda y, a=a, b=b: y["kalan"] is not None and a <= y["kalan"] < b) for a, b in ((0, 1), (1, 3), (3, 6), (6, 12), (12, 30))]
G += [(f"sinyalde {a}-{b} seçenek", lambda y, a=a, b=b: a <= y["n"] <= b) for a, b in ((3, 3), (4, 5), (6, 99))]
G += [("MS ev (1)", lambda y: y["tip"] == "moneyline" and y["sec"] == "home"), ("MS beraberlik (X)", lambda y: y["tip"] == "moneyline" and y["sec"] == "draw"),
      ("MS deplasman (2)", lambda y: y["tip"] == "moneyline" and y["sec"] == "away"),
      ("Handikap ev", lambda y: y["tip"] == "spread" and y["sec"] == "home"), ("Handikap dep", lambda y: y["tip"] == "spread" and y["sec"] == "away"),
      ("Alt/Üst ÜST", lambda y: y["tip"] == "total" and y["sec"] == "over"), ("Alt/Üst ALT", lambda y: y["tip"] == "total" and y["sec"] == "under"),
      ("Takım A/Ü ÜST", lambda y: y["tip"] == "team_total" and y["sec"] == "over"), ("Takım A/Ü ALT", lambda y: y["tip"] == "team_total" and y["sec"] == "under"),
      ("maç sonu", lambda y: y["per"] == 0), ("ilk yarı", lambda y: y["per"] == 1),
      ("kapanışa kadar düşüş DEVAM", lambda y: y["devam"] is True), ("kapanışta düşmedi/geri döndü", lambda y: y["devam"] is False)]
# aynı sinyalde hem MS hem handikap hem A/Ü aynı tarafı gösteriyorsa ("tek yön")
yon = {}
for y in X:
    s = None
    if y["tip"] in ("moneyline", "spread") and y["sec"] in ("home", "away"):
        s = y["sec"]
    elif y["tip"] == "team_total":
        s = ("home" if y["sec"] == "over" else "away") if "Ev" in y["pz"] else ("away" if y["sec"] == "over" else "home")
    if s:
        yon.setdefault(y["sid"], set()).add(s)
G += [("sinyal TEK YÖNE (ev ya da dep) gösteriyor", lambda y: len(yon.get(y["sid"], ())) == 1),
      ("sinyal iki yöne karışık", lambda y: len(yon.get(y["sid"], ())) == 2)]

out = [f"== PİN ANİ {tur} · biten seçenek {len(X)} · sinyal {len({y['sid'] for y in X})}", ""]
out += [o for o in (oz(ad, [y for y in X if f(y)]) for ad, f in G) if o]
out += ["", "fark = gerçek isabet − oranın ima ettiği isabet (artı = o grup oranından daha çok tutuyor)", "", "== TÜM BİTEN SEÇENEKLER (✓ tuttu)"]
for y in sorted(X, key=lambda y: (-y["kaz"], -y["dus"])):
    out.append(f"{'✓' if y['kaz'] else '✗'} {datetime.fromtimestamp(y['t'], TR).strftime('%d.%m %H:%M')} {y['mac'][:38]:38} {y['pz'][:14]:14} {y['ad']:10} "
               f"{y['once']:6.2f}→{y['oran']:5.2f} -%{100 * y['dus']:2.0f} · maça {y['kalan'] or 0:4.1f} sa · {y['n']} seç · son {y['son']}"
               + (f" · kapanış {y['kap']}" if y["kap"] else ""))
os.makedirs(os.path.join(KOK, "static"), exist_ok=True)
open(os.path.join(KOK, "static", "pin_kazan.txt"), "w").write("\n".join(out))
print("\n".join(out[:len(G) + 6]))
print(f"\nTam liste: http://178.104.193.71:8080/static/pin_kazan.txt")
