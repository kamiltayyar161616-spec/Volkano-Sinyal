"""Ucuz A/Ü TERSİ (SADECE OKUR): aynı maçta aynı skorda 3+ çizgide ALT ucuz (iddaa Alt'ı Pinnacle'ın yarısından ucuz veriyor) oluyor mu,
olunca maçlar nasıl bitiyor? 3+ Üst grubuyla yan yana. Kullanım: python3 ucuz_ters.py [gün=14]"""
import os
import sqlite3
import sys
import time

GUN = int(sys.argv[1]) if len(sys.argv) > 1 else 14
c = sqlite3.connect(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ucuz_bot.db"))
sinir = int(time.time()) - GUN * 86400


def grup(yon):
    G = {}
    for iid, g1, g2, cz, dk, oran, h, a, mac in c.execute(
            "SELECT iid, g1, g2, cz, dk, oran, h, a, mac FROM iz WHERE t>? AND sinyal LIKE ?", (sinir, yon + "%")):
        k = (iid, g1, g2)
        x = G.setdefault(k, {"cz": set(), "dk": dk, "h": h, "a": a, "mac": mac, "o": {}})
        x["cz"].add(cz); x["dk"] = min(x["dk"], dk); x["o"][cz] = oran
        if h is not None:
            x["h"], x["a"] = h, a
    return G


def yaz(ad, G, n_min, n_max=99):
    s = [(k, v) for k, v in G.items() if n_min <= len(v["cz"]) <= n_max and v["h"] is not None]
    if not s:
        print(f"{ad}: yok"); return
    ek = [v["h"] + v["a"] - (k[1] + k[2]) for k, v in s]
    n = len(s)
    print(f"{ad}: {n} maç (sonuçsuz {sum(1 for v in G.values() if n_min <= len(v['cz']) <= n_max and v['h'] is None)}) · "
          f"gol gelmedi %{100 * sum(e == 0 for e in ek) / n:.0f} · en çok 1 gol %{100 * sum(e <= 1 for e in ek) / n:.0f} · "
          f"2+ gol %{100 * sum(e >= 2 for e in ek) / n:.0f} · ort. ek gol {sum(ek) / n:.2f} · ort. ilk dk {sum(v['dk'] for _, v in s) / n:.0f}'")
    return s


U, A = grup("Üst"), grup("Alt")
print(f"=== son {GUN} gün · Alt ucuz sinyal: {sum(len(v['cz']) for v in A.values())} çizgi / {len(A)} maç-skor ===")
yaz("🔼 3+ ÜST (bilinen)", U, 3)
s = yaz("🔽 3+ ALT (tersi)", A, 3)
yaz("🔽 1-2 ALT", A, 1, 2)
if s:
    print("son 3+ ALT örnekleri:")
    for k, v in sorted(s, key=lambda x: -x[0][0])[:8]:
        cz = sorted(v["cz"])
        print(f"  {v['mac'][:34]:34} {v['dk']:.0f}' {k[1]}-{k[2]} · Alt {', '.join(f'{z:g}@{v['o'][z]}' for z in cz)} → bitti {v['h']}-{v['a']}")
