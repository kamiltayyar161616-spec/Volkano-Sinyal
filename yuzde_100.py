"""Bültene giriş anında bir seçenekte %90+ (genelde %100) oynanma — o seçenek kazanıyor mu? SADECE OKUR. python3 yuzde_100.py [basket]
'%100' = maç bültene yeni girmiş, ilk kupon(lar) hep aynı seçenekte (iddaa ekranındaki %100)."""
import json, os, sqlite3, sys
from collections import Counter, defaultdict
BASKET = "basket" in sys.argv[1:]
DB = os.path.join("/root/Volkano-Sinyal", "data", "iddaa_yuzde_basket.db" if BASKET else "iddaa_yuzde.db")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
MAC = {r[0]: r[1:] for r in c.execute("SELECT iid, ko, ilk_t FROM mac")}
SON = {r[0]: (r[1], r[2]) for r in c.execute("SELECT iid, ev, dep FROM sonuc WHERE ev IS NOT NULL")}
# toplu ilk yüklemeler (servis açılışı / 48 sa sınırının kalktığı an) yeni giriş sayılmaz
dk = Counter(v[1] // 60 for v in MAC.values())
YENI = {i for i, v in MAC.items() if dk[v[1] // 60] < 15}
MS = 2 if BASKET else 1
ESIK = next((int(a) for a in sys.argv[1:] if a.isdigit()), 90)   # python3 yuzde_100.py 50


def kaz(st, sov, ad, ev, dep):
    ad = str(ad).strip().upper()
    if st == MS:
        return ad == ("1" if ev > dep else "2" if dep > ev else "0")
    try:
        cz = float(sov)
    except (TypeError, ValueError):
        return None
    if ev + dep == cz:
        return None
    return (ev + dep > cz) if ad.startswith(("Ü", "U")) else (ev + dep < cz) if ad.startswith("A") else None


AU = {114} if BASKET else {101}
R = defaultdict(list)
for iid in SON:
    ev, dep = SON[iid]
    snaps = [(t, json.loads(js)) for t, js in c.execute("SELECT t, js FROM snap WHERE iid=? AND t<? ORDER BY t", (iid, MAC[iid][0]))]
    if not snaps:
        continue
    for adim, (t, js) in (("İLK kayıt", snaps[0]), ("SON kayıt", snaps[-1])):
        for mid, (st, sov, o) in js.items():
            if st != MS and st not in AU:
                continue
            for n, odd, pct in o.values():
                if pct is not None and pct >= ESIK and odd:
                    k = kaz(st, sov, n, ev, dep)
                    if k is None:
                        continue
                    pz = "MS" if st == MS else "Alt/Üst"
                    R[(pz, adim, "tümü")].append((k, odd))
                    if iid in YENI and adim == "İLK kayıt":
                        R[(pz, adim, "YENİ giren")].append((k, odd))
                    if pz == "MS":
                        R[(pz, adim, "favori" if odd == min(x[1] for x in o.values() if x[1]) else "favori DEĞİL")].append((k, odd))
                        R[(pz, adim, "oran <1.40" if odd < 1.40 else "oran 1.40-1.79" if odd < 1.80 else "oran 1.80+")].append((k, odd))
print(("BASKET" if BASKET else "FUTBOL"), f"· sonuçlanan {len(SON)} · yeni giren (sonuçlanmış) {len(set(SON) & YENI)} · eşik %{ESIK}+ oynanma")
for key in sorted(R):
    X = R[key]; n = len(X); w = sum(k for k, _ in X)
    roi = sum((o - 1) if k else -1 for k, o in X) / n * 100
    print(f"  {key[0]:8} {key[1]:10} {key[2]:13} n {n:4} · tuttu %{100*w/n:3.0f} · oranın ima ettiği %{100*sum(1/o for _, o in X)/n:3.0f} · ort.oran {sum(o for _, o in X)/n:4.2f} · ROI {roi:+4.0f}%")
