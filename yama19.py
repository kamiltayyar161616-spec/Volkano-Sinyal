"""YAMA19 (21.12 kullanıcı, ucuz_dk2): güç 3+ düşüşe göre alt oran.
düşüş var: 70'e kadar 1.05 (geçmiş 60/60 %100; vergili başa baş %95.8)
düşüş yok: 60'tan önce 1.15 (geçmiş %91; 1.15'te vergili başa baş %88.3 -> kâr), 60+ oynanmaz (%88)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA19" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '''            if dk >= 70:                                               # YAMA18: 70+ veri yok
                continue
            cz, p, yp, grup, sabit = sk + 0.5, P_UCUZ["var+1"], None, ("düşüş var" if dus else "düşüş yok"), (1.10 if dk < 45 else SABIT_ALT_3)   # YAMA18
'''
b = '''            if dk >= 70 or (not dus and dk >= 60):                    # YAMA19: düşüş yok 60+ oynanmaz
                continue
            cz, p, yp, grup, sabit = sk + 0.5, P_UCUZ["var+1"], None, ("düşüş var" if dus else "düşüş yok"), (1.05 if dus else 1.15)   # YAMA19
'''
assert s.count(a) == 1, "YAMA18 satırı yok"
s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA19: güç3 düşüş var 1.05 / yok 1.15]', 1)
open(p, "w").write(s)
print("YAMA19 OK")
