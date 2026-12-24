"""YAMA28 (24.12 kullanıcı: "75. dakikaya kadar 1 gol daha, hepsi %10 kâr bırakacak seviyede"):
İddaa sinyal +1 gol alt oranı = vergi sonrası +%10 kâr seviyesi (isabet verisinden):
  dk <31  : %96 -> 1.17   ·   dk 31-70 : %88 -> 1.29   ·   dk 70-75 : %73 -> 1.58
Dakika sınırı 65 -> 75. YAMA27 yedeği (dk<31 '2 gol daha' @1.36) aynen kalır."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA28" in s:
    print("zaten uygulanmış"); sys.exit(0)
assert "YAMA27" in s, "önce YAMA27"
R = [("WHERE tip = 'ana' AND dk < 65", "WHERE tip = 'ana' AND dk < 75"),
     ('"sabit_alt": SABIT_ALT_3 if (dk or 0) < 31 else 1.20,   # YAMA17',
      '"sabit_alt": IDD_ALT[0] if (dk or 0) < 31 else IDD_ALT[1] if (dk or 0) < 70 else IDD_ALT[2],   # YAMA28   # YAMA17'),
     ('IDD_G2_ALT = 1.36', 'IDD_ALT = (1.17, 1.29, 1.58)   # YAMA28: iddaa sinyal +1 gol alt oran dk <31 / 31-70 / 70-75 (+%10 kâr)\nIDD_G2_ALT = 1.36')]
for a, b in R:
    assert s.count(a) == 1, f"bulunamadı ({s.count(a)}): {a[:60]!r}"
    s = s.replace(a, b, 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA28: iddaa sinyal dk<75, +%10 kâr alt oranları]', 1)
open(p, "w").write(s)
print("YAMA28 OK")
