"""YAMA29 (24.12 kullanıcı): Ucuz güç 2 DÜŞÜŞ VAR, dk<46 — '1 gol daha' 1.08'e ulaşmazsa YEDEK '2 gol daha' (Üst skor+1.5), alt oran 1.36.
Veri (ucuz_g2_dk): güç 2 düşüş var <31' +2 gol %91 (69), 31-45' %87 (53) -> %10 kâr için 1.23 / 1.30; 1.36 güvenli pay.
Sinyal başına tek bahis. YAMA27'nin çizgiye özel alt oran desteğini kullanır."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA29" in s:
    print("zaten uygulanmış"); sys.exit(0)
assert "YAMA27" in s, "önce YAMA27"
a = '                cl, grup, sabit = [(sk + 0.5, .94)], "düşüş var", SABIT_ALT_3'
assert s.count(a) == 1, "güç 2 düşüş var satırı yok"
s = s.replace(a, '                cl, grup, sabit = [(sk + 0.5, .94)] + ([(sk + 1.5, .87, UCUZ_G2_ALT)] if dk < 46 else []), "düşüş var", SABIT_ALT_3   # YAMA29: yedek 2 gol daha', 1)
a = 'IDD_G2_ALT = 1.36'
assert s.count(a) == 1
s = s.replace(a, 'UCUZ_G2_ALT = 1.36   # YAMA29: ucuz güç 2 düşüş var dk<46 yedek "2 gol daha" alt oranı\nIDD_G2_ALT = 1.36', 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA29: ucuz güç2 düşüş var <46 yedek 2 gol @1.36]', 1)
open(p, "w").write(s)
print("YAMA29 OK")
