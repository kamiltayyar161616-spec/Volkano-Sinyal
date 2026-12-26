"""Büyük para tespiti — iddaa oynanma yüzdeleri x oran hareketi (SADECE OKUR). python3 yuzde_para.py [basket]
Pazarlar: futbol MS, Alt/Üst (her çizgi), KG · basket MS, Toplam (her çizgi).
Sinyaller (seçenek bazında, maç başlamadan önceki kayıtlar):
  FAZLA   : son kayıtta oynanma % - oranın ima ettiği % >= +15 puan (kalabalık yüklenmiş)
  AZ      : son kayıtta oynanma % - ima % <= -15 puan (kimse oynamıyor)
  SIÇRAMA : 60 dk içinde oynanma % +8 puan arttı  -> oran da %3+ düştüyse 'PARA+ORAN', düşmediyse 'SADECE PARA'
  ORAN    : ilk->son oran %8+ düştü ama yüzde artmadı (sessiz para / dış piyasa)
Her sinyalde: tuttu %, oranın ima ettiği %, ROI (sinyal anındaki iddaa oranıyla, vergisiz)."""
import json, os, sqlite3, sys
from collections import defaultdict
BASKET = "basket" in sys.argv[1:]
DB = os.path.join("/root/Volkano-Sinyal", "data", "iddaa_yuzde_basket.db" if BASKET else "iddaa_yuzde.db")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
KO = dict(c.execute("SELECT iid, ko FROM mac"))
SON = {r[0]: (r[1], r[2]) for r in c.execute("SELECT iid, ev, dep FROM sonuc WHERE ev IS NOT NULL")}
PZ = {2: "MS", 114: "Toplam"} if BASKET else {1: "MS", 101: "Alt/Üst", 89: "KG"}


def kazandi(st, sov, ad, ev, dep):
    ad = str(ad).strip().upper()
    if PZ.get(st) == "MS":
        k = "1" if ev > dep else "2" if dep > ev else "0"
        return ad == k
    if PZ.get(st) in ("Alt/Üst", "Toplam"):
        try:
            cz = float(sov)
        except (TypeError, ValueError):
            return None
        if ev + dep == cz:
            return None
        u = ev + dep > cz
        return u if ad.startswith("Ü") or ad.startswith("U") else (not u) if ad.startswith("A") else None
    if PZ.get(st) == "KG":
        v = ev > 0 and dep > 0
        return v if ad.startswith("VAR") else (not v) if ad.startswith("YOK") else None
    return None


# seri: (iid, st, sov, seçenek adı) -> [(t, oran, yüzde, ima%)]
SER = defaultdict(list)
for iid, t, js in c.execute("SELECT iid, t, js FROM snap ORDER BY iid, t"):
    if iid not in SON or t >= KO.get(iid, 0):
        continue
    for mid, (st, sov, o) in json.loads(js).items():
        if st not in PZ:
            continue
        L = [(n, odd, pct or 0) for n, odd, pct in o.values() if odd and odd > 1]
        tp = sum(x[2] for x in L)
        if len(L) < 2 or tp <= 0:
            continue
        top = sum(1 / x[1] for x in L)
        for n, odd, pct in L:      # yüzde -> pazar içi PAY (iddaa yüzdeleri pazar içinde 100'e tamamlanmıyor, boşlar 0)
            SER[(iid, st, str(sov), n)].append((t, odd, 100 * pct / tp, 100 / odd / top))

R = defaultdict(list)          # (pazar, sinyal) -> [(tuttu, oran)]
for (iid, st, sov, n), L in SER.items():
    ev, dep = SON[iid]
    k = kazandi(st, sov, n, ev, dep)
    if k is None:
        continue
    pz = PZ[st]
    t1, o1, p1, i1 = L[-1]
    R[(pz, "HEPSİ (kıyas, son oran)")].append((k, o1))
    if p1 - i1 >= 15:
        R[(pz, "FAZLA oynanan (% − ima ≥ +15)")].append((k, o1))
    if p1 - i1 <= -15:
        R[(pz, "AZ oynanan (% − ima ≤ −15)")].append((k, o1))
    # sıçrama: 60 dk penceresinde +8 puan
    sic = None
    for a in range(len(L)):
        for b in range(a + 1, len(L)):
            if L[b][0] - L[a][0] > 3600:
                break
            if L[b][2] - L[a][2] >= 8:
                sic = (a, b); break
        if sic:
            break
    if sic:
        a, b = sic
        oran_dustu = L[b][1] <= L[a][1] * 0.97
        R[(pz, "SIÇRAMA: PARA+ORAN düştü" if oran_dustu else "SIÇRAMA: SADECE PARA")].append((k, L[b][1]))
    if L[-1][1] <= L[0][1] * 0.92 and L[-1][2] - L[0][2] < 2:
        R[(pz, "ORAN %8+ düştü, yüzde artmadı")].append((k, L[-1][1]))
    if L[-1][1] <= L[0][1] * 0.92 and L[-1][2] - L[0][2] >= 5:
        R[(pz, "ORAN %8+ düştü VE yüzde +5")].append((k, L[-1][1]))

print(("BASKET" if BASKET else "FUTBOL"), f"· sonuçlanan maç {len(SON)}")
for pz in dict.fromkeys(p for p, _ in R):
    print(f"\n== {pz} ==")
    for (p, ad), X in sorted(R.items(), key=lambda kv: kv[0][1]):
        if p != pz:
            continue
        n = len(X); w = sum(k for k, _ in X)
        roi = sum((o - 1) if k else -1 for k, o in X) / n * 100
        ima = sum(1 / o for _, o in X) / n * 100    # marjlı
        print(f"  {ad:34} n {n:4} · tuttu %{100*w/n:3.0f} · ima %{ima:3.0f} · ort.oran {sum(o for _, o in X)/n:4.2f} · ROI {roi:+4.0f}%")
print("\n(oynanma = pazar içi pay; ima marjlı. Kıyas: HEPSİ satırının ROI'si (iddaa marjı). Sinyal ROI'si HEPSİ'den belirgin iyi VE 0'ın üstündeyse işe yarar; n < 50 güvenme)")
