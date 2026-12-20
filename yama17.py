"""YAMA17 (21.12 kullanıcı): İddaa Sinyal dakika sınırı 31 -> 65, alt oran dakikaya göre:
dk < 31 -> 1.08 (geçmiş +1 gol %96, başa baş 1.05) · dk 31-65 -> 1.20 (+1 gol %86-88, başa baş 1.16-1.19). 65+ oynanmaz."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA17" in s:
    print("zaten uygulanmış"); sys.exit(0)
R = [('FROM s WHERE tip = \'ana\' AND dk < 31', 'FROM s WHERE tip = \'ana\' AND dk < 65'),
     ('''"iid": iid, "kaynak": "iddaa_sinyal", "p": 0.93, "yp": None, "sabit_alt": SABIT_ALT_3})''',
      '''"iid": iid, "kaynak": "iddaa_sinyal", "p": 0.93, "yp": None, "sabit_alt": SABIT_ALT_3 if (dk or 0) < 31 else 1.20})   # YAMA17'''),
     ('def _yeni_kuponlar(oynanan):\n', 'def _yeni_kuponlar(oynanan):   # YAMA17: dk < 65 (31-65 alt oran 1.20)\n')]
for a, b in R:
    assert s.count(a) == 1, ("bulunamadı", a[:60])
    s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA17: iddaa sinyal dk<65, 31-65 alt 1.20]', 1)
open(p, "w").write(s)
print("YAMA17 OK")
