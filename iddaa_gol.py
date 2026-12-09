"""09.12 kullanıcı: "gollü geçecek maçlar için bir işaret var mı" — İddaa Sinyal'in takım-golü sinyali gelen maçlarda
MAÇ TOPLAMI kaç gol daha oluyor? +2 / +3 gol, Pinnacle'ın o anki MS Alt/Üst ihtimaliyle ve 1xBet ≈ 0.94/Pinnacle fiyatıyla ROI. SADECE OKUR.
Kullanım: python3 iddaa_gol.py"""
from collections import defaultdict

import canli_madenci as CM
import iddaa_sinyal as I


def p_ust(R, L, g1, g2, t):
    """Pinnacle: MS Üst L ihtimali (st 14), t'den en çok 180 sn önce, aynı skor"""
    best = None
    for x in R:
        if x["st"] == "14" and x["n"] == "Üst" and x["L"] is not None and abs(x["L"] - L) < 1e-9 and (x["g1"], x["g2"]) == (g1, g2) \
                and t - 180 <= x["t"] <= t + 30:
            if best is None or abs(x["t"] - t) < abs(best["t"] - t):
                best = x
    return best["p"] if best else None


M = defaultdict(list)
for l in open(I.TT, encoding="utf-8", errors="ignore"):
    x = I.kayit(l)
    if x:
        M[x["iid"]].append(x)
K = {}
for i, R in M.items():
    R.sort(key=lambda z: z["t"])
    K[i] = (next((r["mid"] for r in R if r["mid"]), None), R[0]["t"], max(r["g1"] for r in R), max(r["g2"] for r in R))
S = CM.sonuclar(K)
O = []
for i, R in M.items():
    r = S.get(i)
    if not r or r[0] is None:
        continue
    gor = set()
    for s in I.sinyaller(R):
        if s["n"] != 1 or s["dk"] > 85:                  # sinyalin ilk anı (güç 1), her maç-skor-yön bir kez
            continue
        k = (s["yon"], s["g1"], s["g2"])
        if k in gor:
            continue
        gor.add(k)
        g = s["g1"] + s["g2"]
        ek = r[0] + r[1] - g
        if ek < 0:
            continue
        O.append(dict(t=s["t"], iid=i, dk=s["dk"], g=g, ek=ek, p2=p_ust(R, g + 1.5, s["g1"], s["g2"], s["t"]), p3=p_ust(R, g + 2.5, s["g1"], s["g2"], s["t"]),
                      p1=p_ust(R, g + 0.5, s["g1"], s["g2"], s["t"])))


def satir(ad, L):
    n = len(L)
    if not n:
        return
    out = f"  {ad:24} n={n:4d} · golsüz %{100 * sum(o['ek'] == 0 for o in L) / n:3.0f}"
    for j in (1, 2, 3):
        w = sum(o["ek"] >= j for o in L)
        Lp = [o for o in L if o[f"p{j}"]]
        pin = 100 * sum(o[f"p{j}"] for o in Lp) / len(Lp) if Lp else None
        roi = 100 * sum((0.94 / o[f"p{j}"] - 1) if o["ek"] >= j else -1 for o in Lp) / len(Lp) if Lp else None
        orn = sum(0.94 / o[f"p{j}"] for o in Lp) / len(Lp) if Lp else None
        out += (f" | +{j}: %{100 * w / n:3.0f} (Pin %{pin:3.0f} · oran~{orn:4.2f} · ROI {roi:+4.0f}%)" if Lp else f" | +{j}: %{100 * w / n:3.0f}")
    print(out)


print(f"=== İddaa Sinyal (takım golü ucuz) gelen maçlarda MAÇ TOPLAMI · {len(O)} sinyal ===")
for ad, f in (("0-15'", lambda o: o["dk"] < 16), ("16-30'", lambda o: 16 <= o["dk"] < 31), ("31-45'", lambda o: 31 <= o["dk"] < 46),
              ("46-60'", lambda o: 46 <= o["dk"] < 61), ("61-75'", lambda o: 61 <= o["dk"] < 76), ("76-85'", lambda o: o["dk"] >= 76)):
    satir(ad, [o for o in O if f(o)])
print("skora göre (0-30'):")
for ad, f in (("0-0", lambda o: o["g"] == 0), ("1 gol", lambda o: o["g"] == 1), ("2+ gol", lambda o: o["g"] >= 2)):
    satir(ad, [o for o in O if o["dk"] < 31 and f(o)])
print("\n+k = sinyalden sonra maçta en az k gol daha (MS Üst skor+k-0.5). Pin = Pinnacle'ın o anki ihtimali. ROI 1xBet ≈ 0.94/Pinnacle fiyatıyla.")


# ---------------- 09.12 doğrulama: gecikme filtresi + zaman bölmesi
Z = I.zaman_cizelgesi({o["iid"] for o in O})


def ilk_gol(iid, t, g):
    L = Z.get(iid) or []
    for i, (tt, a1, a2) in enumerate(L):
        if tt <= t or a1 + a2 <= g:
            continue
        if any(x[1] + x[2] < a1 + a2 for x in L[i + 1:] if x[0] - tt <= I.KALICI):
            continue                                      # iptal edilen gol
        return tt - t
    return None


T = [o for o in O if Z.get(o["iid"])]                     # sadece gol saati kesin bilinen maçlar
temiz = [o for o in T if not ((ilk_gol(o["iid"], o["t"], o["g"]) or 10 ** 9) <= I.OYNANAMAZ)]
temiz.sort(key=lambda o: o["t"])
kes = temiz[int(len(temiz) * 0.6)]["t"] if temiz else 0
print(f"\n=== DOĞRULAMA · gol saati bilinen {len(T)} sinyal · ilk 90 sn'de gol gelenler çıkarıldı -> {len(temiz)} · öğrenme (eski %60) | sınama (yeni %40) ===")
for ad, f in (("0-30'", lambda o: o["dk"] < 31), ("31-45'", lambda o: 31 <= o["dk"] < 46), ("46-60'", lambda o: 46 <= o["dk"] < 61)):
    for d_ad, d in (("öğrenme", lambda o: o["t"] < kes), ("sınama", lambda o: o["t"] >= kes)):
        satir(f"{ad} · {d_ad}", [o for o in temiz if f(o) and d(o)])
