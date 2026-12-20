"""YAMA-ERKEN3 (21.12): erken uyarı GÜÇ 2 yaklaşma moduna. kafes_yak: güç 2 anlarının %28'inde 2 çizgi ≤0.60'a ~104 sn önce iniyor (güç 3'te %6-11).
Şart: dk<75, gerçek güç < 2, ≤0.60 olan Üst yarım çizgi ≥2, iki tur üst üste. Kayıt tip='yak2'; 10 dk sonra güç 2 geldi mi / gol."""
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "YAMA-ERKEN3" not in s, "zaten var"
R = [("ER_PAY, ER_DK = 0.08, 75", "ER_PAY, ER_DK = 0.08, 75\nER_HEDEF, ER_YAK = 2, 0.60   # YAMA-ERKEN3: güç 2 yaklaşma — ≤0.60 çizgi ≥2 iken gerçek güç < 2"),
     ("        n_yak += r <= ESIK + ER_PAY\n", "        n_yak += r <= ER_YAK\n"),
     ("    if n_sin >= 3 or n_yak < 3:\n", "    if n_sin >= ER_HEDEF or n_yak < ER_HEDEF:\n"),
     ('"yak", x["n_sin"], x["n_yak"]', '"yak2", x["n_sin"], x["n_yak"]'),
     ("            if len(gor) >= 3:\n", "            if len(gor) >= ER_HEDEF:\n")]
for a, b in R:
    assert s.count(a) == 1, "yok: " + a[:50]
    s = s.replace(a, b)
open(p, "w").write(s)
print("YAMA-ERKEN3 TAMAM")
