"""Ucuz A/Ü: AYNI MAÇTA TEKRAR 3+ (SADECE OKUR). Bir maçta 3+ Üst sinyali geldi, gol oldu, yeni skorda yine 3+ geldiyse ne oluyor?
1. 3+ ile tekrar 3+ karşılaştırması: ek gol, orta çizgi tuttu mu, ilk gol ne zaman. Kullanım: python3 ucuz_tekrar.py [gün=14]"""
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone

GUN = int(sys.argv[1]) if len(sys.argv) > 1 else 14
TR = timezone(timedelta(hours=3))
c = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'ucuz_bot.db')}?mode=ro", uri=True)
G = {}
for iid, mac, g1, g2, t, dk, cz, r, h, a, gs in c.execute(
        "SELECT iid, mac, g1, g2, t, dk, cz, r, h, a, gol_sn FROM iz WHERE t>? AND sinyal LIKE 'Üst%' ORDER BY t", (int(time.time()) - GUN * 86400,)):
    x = G.setdefault((iid, g1, g2), {"iid": iid, "mac": mac, "g": g1 + g2, "skor": f"{g1}-{g2}", "t": t, "dk": dk, "cz": {}, "h": h, "a": a, "gs": gs})
    if t - x["t"] <= 60:
        x["cz"][cz] = r
    if h is not None:
        x["h"], x["a"] = h, a
    if gs is not None and x["gs"] is None:
        x["gs"] = gs
U = sorted((x for x in G.values() if len(x["cz"]) >= 3), key=lambda x: x["t"])
M = {}
for x in U:
    onceki = M.get(x["iid"])
    x["sira"] = 1 if not onceki else onceki["sira"] + 1
    x["ara_dk"] = None if not onceki else round((x["t"] - onceki["t"]) / 60, 1)
    cz = sorted(x["cz"]); x["orta"] = cz[(len(cz) - 1) // 2]
    M[x["iid"]] = x


def ozet(ad, L):
    L = [x for x in L if x["h"] is not None]
    if not L:
        print(f"{ad}: yok"); return
    n = len(L)
    ek = [x["h"] + x["a"] - x["g"] for x in L]
    gs = [x["gs"] for x in L if x["gs"] is not None and x["gs"] >= 0]
    print(f"{ad}: {n} · ek gol ort {sum(ek) / n:.2f} · +1 %{100 * sum(e >= 1 for e in ek) / n:.0f} · +2 %{100 * sum(e >= 2 for e in ek) / n:.0f} · "
          f"+3 %{100 * sum(e >= 3 for e in ek) / n:.0f} · orta çizgi tuttu %{100 * sum(x['h'] + x['a'] > x['orta'] for x in L) / n:.0f}"
          + (f" · ilk gol medyan {sorted(gs)[len(gs) // 2] / 60:.1f} dk, 10 dk içinde %{100 * sum(g <= 600 for g in gs) / len(gs):.0f}" if gs else ""))


print(f"=== son {GUN} gün · 3+ Üst grubu {len(U)} · maç {len(M)} · tekrar 3+ olan maç {sum(1 for x in M.values() if x['sira'] > 1)} ===")
ozet("1. 3+ (maçtaki ilk)", [x for x in U if x["sira"] == 1])
ozet("   ilkinden sonra tekrar gelen maçlar", [x for x in U if x["sira"] == 1 and M[x["iid"]]["sira"] > 1])
ozet("   tekrar gelmeyen maçlar", [x for x in U if x["sira"] == 1 and M[x["iid"]]["sira"] == 1])
ozet("TEKRAR 3+ (2. ve sonrası)", [x for x in U if x["sira"] > 1])
ozet("   ilkinden ≤10 dk sonra", [x for x in U if x["sira"] > 1 and x["ara_dk"] <= 10])
ozet("   ilkinden >10 dk sonra", [x for x in U if x["sira"] > 1 and x["ara_dk"] > 10])
print("\nTekrar 3+ olan maçlar (en yeni üstte):")
for i in sorted({x["iid"] for x in U if x["sira"] > 1}, key=lambda i: -M[i]["t"])[:15]:
    L = [x for x in U if x["iid"] == i]
    son = f"{L[-1]['h']}-{L[-1]['a']}" if L[-1]["h"] is not None else "sürüyor"
    print(f"  {L[0]['mac'][:36]:36} son {son:7} · " + " → ".join(
        f"{datetime.fromtimestamp(x['t'], TR):%H:%M} {x['dk']:.0f}' {x['skor']} Ü{x['orta']:g}" + (f" (+{x['ara_dk']:g}dk)" if x["ara_dk"] else "")
        + (f" gol+{x['gs'] // 60}dk" if x["gs"] is not None and x["gs"] >= 0 else "") for x in L))
