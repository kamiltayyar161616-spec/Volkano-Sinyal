"""YAMA27 (24.12 kullanıcı): İddaa sinyal dk<31 — "1 gol daha" (Üst skor+0.5) oranı < 1.08 ise YEDEK "2 gol daha" (Üst skor+1.5), alt oran 1.36.
Veri: dk<31 iddaa sinyallerinde 2 gol daha %88 (291), Volkano oranıyla ROI +%19 (176, ort 1.51). Sinyal başına yine tek bahis.
cizgi elemanı (cz, p, alt_oran) olabilir: çizgiye özel alt oran (yoksa eskisi gibi sabit_alt / min_oran)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA27" in s:
    print("zaten uygulanmış"); sys.exit(0)
R = [('''    for cz, p in k["cizgi"]:
        g, b = _bahis(dict(k, cz=cz))
        lim = k.get("sabit_alt") or min_oran(p)                 # YAMA15''',
      '''    for x_ in k["cizgi"]:
        cz, p = x_[0], x_[1]
        g, b = _bahis(dict(k, cz=cz))
        lim = (x_[2] if len(x_) > 2 else None) or k.get("sabit_alt") or min_oran(p)   # YAMA27: çizgiye özel alt oran   # YAMA15'''),
     ('''"iid": iid, "kaynak": "iddaa_sinyal", "p": 0.93, "yp": None, "sabit_alt": SABIT_ALT_3 if (dk or 0) < 31 else 1.20})   # YAMA17''',
      '''"iid": iid, "kaynak": "iddaa_sinyal", "p": 0.93, "yp": None, "sabit_alt": SABIT_ALT_3 if (dk or 0) < 31 else 1.20,   # YAMA17
                    "cizgi": [(g1 + g2 + 0.5, 0.93)] + ([(g1 + g2 + 1.5, 0.88, IDD_G2_ALT)] if (dk or 0) < 31 else [])})   # YAMA27: yedek 2 gol daha'''),
     ('def _yeni_kuponlar(oynanan):', 'IDD_G2_ALT = 1.36   # YAMA27: iddaa sinyal dk<31 yedek "2 gol daha" alt oranı (24.12 kullanıcı)\n\n\ndef _yeni_kuponlar(oynanan):')]
for a, b in R:
    assert s.count(a) == 1, f"bulunamadı ({s.count(a)}): {a[:60]!r}"
    s = s.replace(a, b, 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA27: iddaa dk<31 yedek 2 gol daha @1.36]', 1)
open(p, "w").write(s)
print("YAMA27 OK")
