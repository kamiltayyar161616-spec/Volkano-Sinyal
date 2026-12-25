"""iddaa oynanma yüzdeleri — ilk analiz (SADECE OKUR). python3 yuzde_analiz.py [basket]
Soru: bültene ilk girdiği andaki (ve sonradan artan) yüzde, kazanan seçeneği gösteriyor mu? Oranın üstünde kazandırıyor mu?"""
import json, os, sqlite3, sys, time
from collections import defaultdict
KOK = "/root/Volkano-Sinyal"
BASKET = "basket" in sys.argv[1:]
DB = os.path.join(KOK, "data", "iddaa_yuzde_basket.db" if BASKET else "iddaa_yuzde.db")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
MAC = {r[0]: r[1:] for r in c.execute("SELECT iid, ev, dep, ko, ilk_t FROM mac")}
SON = {r[0]: r[1:] for r in c.execute("SELECT iid, iy_ev, iy_dep, ev, dep FROM sonuc WHERE ev IS NOT NULL")}
T0 = min(v[3] for v in MAC.values())
YENI = {i for i, v in MAC.items() if v[3] > T0 + 1800}          # servis açıldıktan sonra bültene GİREN maçlar
print(f"maç {len(MAC)} · servis sonrası bültene giren (yeni) {len(YENI)} · sonuçlanan {len(SON)} (yeni olan {len(set(SON) & YENI)})")

# yeni maçlar başlamadan kaç saat önce giriyor
if YENI:
    h = sorted((MAC[i][2] - MAC[i][3]) / 3600 for i in YENI)
    q = lambda p: h[min(len(h) - 1, int(p * len(h)))]
    print(f"yeni maç bültene giriş → başlama: medyan {q(.5):.1f} sa · %10 {q(.1):.1f} · %90 {q(.9):.1f} sa")
    saat = defaultdict(int)
    for i in YENI:
        saat[time.gmtime(MAC[i][3] + 3 * 3600).tm_hour] += 1
    print("giriş saati (TR):", " ".join(f"{k:02d}:{v}" for k, v in sorted(saat.items())))

MS_ST = 2 if BASKET else 1
AU_ST, AU_SOV = (114, None) if BASKET else (101, "2.5")
S = defaultdict(list)
for iid, t, js in c.execute("SELECT iid, t, js FROM snap ORDER BY iid, t"):
    if iid in SON and t < MAC[iid][2]:
        S[iid].append((t, json.loads(js)))


def pazar(js, st, sov=None):
    for mid, (s, v, o) in js.items():
        if s == st and (sov is None or str(v) == sov):
            return {str(n).strip(): (odd, pct) for n, odd, pct in o.values() if odd}
    return None


def kazanan_ms(iid):
    _, _, ev, dep = SON[iid]
    return "1" if ev > dep else "2" if dep > ev else "0"


def kazanan_au(iid, sov):
    _, _, ev, dep = SON[iid]
    return "Üst" if ev + dep > float(sov) else "Alt"


def rapor(ad, secimler):
    """secimler: [(seçilen, kazanan, oran)]"""
    n = len(secimler)
    if not n:
        print(f"  {ad:44} yok"); return
    w = sum(s == k for s, k, _ in secimler)
    roi = sum((o - 1) if s == k else -1 for s, k, o in secimler) / n * 100
    ort = sum(o for *_, o in secimler) / n
    bek = sum(1 / o for *_, o in secimler) / n * 100
    print(f"  {ad:44} n {n:3} · tuttu %{100*w/n:4.0f} (oranın ima ettiği %{bek:3.0f}) · ort.oran {ort:4.2f} · ROI {roi:+5.0f}%")


for grup, kume in (("TÜM sonuçlanan", set(S)), ("YENİ giren (ilk an gerçekten bülten girişi)", set(S) & YENI)):
    print(f"\n== {grup}: {len(kume)} maç ==")
    for pad, st, sov, kaz in (("MS", MS_ST, None, kazanan_ms), ("Alt/Üst " + (AU_SOV or "ana"), AU_ST, AU_SOV, None)):
        A = defaultdict(list)
        for iid in kume:
            L = [(t, pazar(js, st, sov)) for t, js in S[iid]]
            L = [(t, p) for t, p in L if p and all(v[1] is not None for v in p.values())]
            if len(L) < 1:
                continue
            p0, p1 = L[0][1], L[-1][1]
            if kaz:
                k = kaz(iid)
            else:
                if not sov:
                    continue
                k = kazanan_au(iid, sov)
            top0 = max(p0, key=lambda x: p0[x][1]); fav0 = min(p0, key=lambda x: p0[x][0])
            A["ilk an en çok oynanan"].append((top0, k, p0[top0][0]))
            A["ilk an oran favorisi (kıyas)"].append((fav0, k, p0[fav0][0]))
            if top0 != fav0:
                A["ilk an en çok oynanan ≠ favori"].append((top0, k, p0[top0][0]))
            top1 = max(p1, key=lambda x: p1[x][1])
            A["son an en çok oynanan (son oranla)"].append((top1, k, p1[top1][0]))
            for x in p0:
                if x in p1 and p1[x][1] - p0[x][1] >= 5 and p1[x][0] < p0[x][0]:
                    A["yüzde +5 puan arttı VE oran düştü"].append((x, k, p0[x][0]))
                if x in p1 and p1[x][1] - p0[x][1] >= 5 and p1[x][0] >= p0[x][0]:
                    A["yüzde +5 arttı ama oran düşmedi"].append((x, k, p0[x][0]))
        print(f" {pad}:")
        for ad in ("ilk an oran favorisi (kıyas)", "ilk an en çok oynanan", "ilk an en çok oynanan ≠ favori", "son an en çok oynanan (son oranla)",
                   "yüzde +5 puan arttı VE oran düştü", "yüzde +5 arttı ama oran düşmedi"):
            rapor(ad, A.get(ad, []))
print("\n(ROI 1 birim, iddaa oranıyla, vergi yok. 'yüzde +5 arttı VE oran düştü' = ilk oranla oynanmış sayılır)")
