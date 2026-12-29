"""YAMA38 (29.12 kullanıcı: 1.60): iddaa sinyal 0-30 dk +1.5 Üst alt oranı 1.30 -> 1.60.
Gerekçe (iddaa_sinyal_tum.json, 231 Volkano kuponu): oran ≥1.60 oynanabilir 47 bahis vergili +%37 (eski +%51 / yeni +%25); 1.40 altı ≈ 0 / −."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA38" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '"iddaa": ((31, 1.30, .87),'
assert s.count(a) == 1, "YAMA37 tablosu bulunamadı"
s = s.replace(a, '"iddaa": ((31, 1.60, .87),   # YAMA38: 1.30 -> 1.60\n', 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA38: iddaa 0-30 alt 1.60]', 1)
open(p, "w").write(s)
print("YAMA38 OK")
