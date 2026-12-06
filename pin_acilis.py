"""06.12 kullanıcı: iddaa'daki 'canlıya geçince oranları düşürme' Pinnacle'da da var mı? (SADECE OKUR)
Kaynak: 7M oran zaman serisi (px-odds.7mdt.com/DataByLive2/<id>_ou.js / _ah.js — m7_arsiv ile aynı izinli yol).
Her maçta Pinnacle: maç öncesi SON nokta -> maç içi İLK nokta (dakika ≤ 3, skor 0-0).
Bakılan: marj (iki tarafın ihtimal toplamı) değişimi, aynı çizgide iki tarafın oran değişimi, çizgi kayması.
  python3 pin_acilis.py [maç_sayısı=300] [büro=Pinnacle Sports]"""
import json, re, sqlite3, sys, time
from statistics import mean, median
import m7_arsiv as A

N = int(sys.argv[1]) if len(sys.argv) > 1 else 300
BURO = sys.argv[2] if len(sys.argv) > 2 else "Pinnacle Sports"


def nokta(body, buro):
    """-> (maç öncesi son [t, çizgi, o1, o2], maç içi ilk [t, dk, skor, çizgi, o1, o2]) ya da None"""
    for blk in re.split(r"p\['\d+'\]\s*=\s*", body)[1:]:
        nm = re.search(r"'name':'([^']*)'", blk)
        if not nm or nm.group(1) != buro:
            continue
        on, ic = [], []
        for e in re.findall(r"\{([^{}]*'dt':[^{}]*)\}", blk):
            g = dict(re.findall(r"'(\w+)':'([^']*)'", e))
            t = A.t8(g.get("dt"))
            try:
                v = [float(g["p3"]), float(g["p1"]), float(g["p2"])]
            except (KeyError, ValueError):
                continue
            if not t or v[1] <= 1 or v[2] <= 1:
                continue
            if g.get("htime"):
                try:
                    dk = int(re.sub(r"\D", "", g["htime"]) or 99)
                except ValueError:
                    dk = 99
                ic.append((t, dk, g.get("score", ""), *v))
            else:
                on.append((t, *v))
        if not on or not ic:
            return None
        on.sort(key=lambda x: x[0]); ic.sort(key=lambda x: x[0])
        ilk = ic[0]
        if ilk[1] > 3 or (ilk[2] and ilk[2].replace(" ", "") not in ("0-0", "")):
            return None
        return on[-1], ilk
    return None


def ozet(ad, R):
    if not R:
        print(f"\n== {ad}: veri yok"); return
    ayni = [r for r in R if abs(r["L0"] - r["L1"]) < 1e-9]
    print(f"\n== {ad}: {len(R)} maç · çizgi aynı kalan {len(ayni)} · kayan {len(R) - len(ayni)}")
    print(f"   marj (iki taraf ihtimal toplamı − 1): maç öncesi ort %{100 * mean(r['m0'] for r in R):.2f} -> canlı ilk ort %{100 * mean(r['m1'] for r in R):.2f}"
          f" · medyan değişim {100 * median(r['m1'] - r['m0'] for r in R):+.2f} puan")
    if ayni:
        for i, yan in ((0, "1. taraf (Üst / Ev)"), (1, "2. taraf (Alt / Dep)")):
            d = [(r["o1"][i] - r["o0"][i]) / r["o0"][i] for r in ayni]
            print(f"   aynı çizgide {yan}: ort değişim %{100 * mean(d):+.2f} · düşen %{round(100 * sum(1 for x in d if x < -0.005) / len(d))}"
                  f" · yükselen %{round(100 * sum(1 for x in d if x > 0.005) / len(d))} · sabit %{round(100 * sum(1 for x in d if abs(x) <= 0.005) / len(d))}")
        fav = [(min(r["o1"][0], r["o1"][1]) - min(r["o0"][0], r["o0"][1])) / min(r["o0"][0], r["o0"][1]) for r in ayni]
        dus_ikisi = sum(1 for r in ayni if r["o1"][0] < r["o0"][0] - 0.005 and r["o1"][1] < r["o0"][1] - 0.005)
        print(f"   aynı çizgide maç öncesi FAVORİ tarafın oranı: ort değişim %{100 * mean(fav):+.2f} · iki taraf BİRDEN düşen maç %{round(100 * dus_ikisi / len(ayni))}")
    if len(R) - len(ayni):
        k = [r["L1"] - r["L0"] for r in R if abs(r["L0"] - r["L1"]) >= 1e-9]
        print(f"   çizgi kayması: yukarı {sum(1 for x in k if x > 0)} · aşağı {sum(1 for x in k if x < 0)} · ort {mean(k):+.2f}")
    print(f"   maç öncesi son nokta ile canlı ilk nokta arası medyan {median(r['ara'] for r in R):.0f} dk · canlı ilk nokta dakikası medyan {median(r['dk'] for r in R):.0f}")


c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=30)
ids = [r[0] for r in c.execute("SELECT id FROM mac WHERE ou LIKE ? ORDER BY id DESC LIMIT ?", (f'%"{BURO}"%', N * 2))]
c.close()
print(f"{BURO} · arşivden {len(ids)} aday maç, {N} tanesine bakılacak (7M zaman serisi)")
OU, AH = [], []
bak = 0
for i in ids:
    if bak >= N:
        break
    bak += 1
    for tur, L in (("ou", OU), ("ah", AH)):
        st, b = A.get(f"https://px-odds.7mdt.com/DataByLive2/{i}_{tur}.js")
        time.sleep(A.BEKLE)
        if st != 200:
            continue
        p = nokta(b, BURO)
        if not p:
            continue
        (t0, L0, a0, b0), (t1, dk, sk, L1, a1, b1) = p
        L.append({"L0": L0, "L1": L1, "o0": (a0, b0), "o1": (a1, b1), "m0": 1 / a0 + 1 / b0 - 1, "m1": 1 / a1 + 1 / b1 - 1,
                  "ara": (t1 - t0).total_seconds() / 60, "dk": dk})
    if bak % 50 == 0:
        print(f"  {bak} maç tarandı · Alt/Üst {len(OU)} · Handikap {len(AH)}", flush=True)
ozet(f"{BURO} ALT/ÜST (maç öncesi son -> canlı ilk, 0-3. dk, 0-0)", OU)
ozet(f"{BURO} ASYA HANDİKAP (maç öncesi son -> canlı ilk, 0-3. dk, 0-0)", AH)
