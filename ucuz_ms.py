"""Ucuz A/Ü'nün MAÇ SONUCU karşılığı (SADECE OKUR): iddaa canlıda MS (ve A/Ü dışı diğer pazarlar) seçeneğini Pinnacle adilinin yarısından
ucuz (değer r = iddaa oranı × Pinnacle ihtimali ≤ 0.50) verdiğinde ne oluyor? Aynı anda (aynı skor, 2 dk içinde) 3+ ucuz seçenek var mı?
Kaynak: /root/iddaa-bot/test_tum.jsonl (p = o anki Pinnacle ihtimali) + canli_madenci sonuç/pazar yorumu.
Kullanım: python3 ucuz_ms.py [eşik=0.50]"""
import sys
from collections import defaultdict

import canli_madenci as CM

ESIK = float(sys.argv[1]) if len(sys.argv) > 1 else 0.50
X = CM.hazirla(lambda d: d)
ilk = {}
for x in sorted(X, key=lambda z: z["t"]):
    if x["r"] > ESIK or x["odd"] < 1.20 or x["st"] == "14":
        continue
    k = (x["iid"], x["st"], x["L"], x["n"], x["g1"], x["g2"])
    if k not in ilk:
        ilk[k] = x


def ad(x):
    return f"{x['pazar']} {x['n']}{'' if x['L'] is None else ' ' + format(x['L'], 'g')}"


def satir(baslik, L):
    if not L:
        print(f"  {baslik}: yok"); return
    n = len(L); w = sum(x["w"] for x in L)
    roi = sum((x["odd"] - 1) if x["w"] else -1 for x in L) / n
    print(f"  {baslik}: n={n} · tuttu %{100 * w / n:.0f} · Pinnacle'a göre %{100 * sum(x['p'] for x in L) / n:.0f} · "
          f"ort. oran {sum(x['odd'] for x in L) / n:.2f} · ROI {100 * roi:+.0f}%")


T = list(ilk.values())
print(f"=== değer ≤ {ESIK} (A/Ü hariç) · ucuz seçenek {len(T)} · maç {len({x['iid'] for x in T})} ===")
print("MS 1X2:")
for s in ("1", "0", "2"):
    satir(f"MS {'X' if s == '0' else s} ucuz", [x for x in T if x["pazar"] == "MS 1X2" and x["n"] in ((s, "X") if s == "0" else (s,))])
print("Pazarlara göre (en çok 12):")
P = defaultdict(list)
for x in T:
    P[x["pazar"]].append(x)
for k, L in sorted(P.items(), key=lambda z: -len(z[1]))[:12]:
    satir(k[:28], L)

G = defaultdict(list)                                    # aynı maç + aynı skor
for x in T:
    G[(x["iid"], x["g1"], x["g2"])].append(x)
U3, U12 = [], []
for k, L in G.items():
    L.sort(key=lambda z: z["t"])
    an = [x for x in L if x["t"] - L[0]["t"] <= 120]        # ilk ucuzdan 2 dk içinde
    (U3 if len({ad(x) for x in an}) >= 3 else U12).append(an)
print(f"AYNI ANDA (aynı skor, 2 dk) 3+ ucuz seçenek: {len(U3)} maç-skor · 1-2 seçenek: {len(U12)}")
satir("3+ gruptaki seçenekler", [x for g in U3 for x in g])
satir("1-2 gruptaki seçenekler", [x for g in U12 for x in g])
for g in sorted(U3, key=lambda z: -z[0]["t"])[:10]:
    x0 = g[0]
    print(f"  {x0['iid']} {x0['dk']:.0f}' {x0['g1']}-{x0['g2']} · " +
          ", ".join(f"{ad(x)}@{x['odd']}{'✅' if x['w'] else '❌'}" for x in g[:6]))
