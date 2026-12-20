"""YAMA18 (21.12 kullanıcı, ucuz_dk analizi): dakikaya göre alt oran.
güç 3+: dk<45 -> 1.10 (geçmiş %92-93, başa baş 1.09-1.10) · 45-70 -> 1.08 (%95-97) · 70+ oynanmaz (veri yok)
güç 2 düşüş var: 70'e kadar 1.08 (%98-100; eskiden 60-75 arası 1.21 istiyordu) · 70+ oynanmaz (%92). güç 2 düşüş yok DEĞİŞMEDİ."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA18" in s:
    print("zaten uygulanmış"); sys.exit(0)
R = [('''            cz, p, yp, grup, sabit = sk + 0.5, P_UCUZ["var+1"], None, ("düşüş var" if dus else "düşüş yok"), SABIT_ALT_3
''', '''            if dk >= 70:                                               # YAMA18: 70+ veri yok
                continue
            cz, p, yp, grup, sabit = sk + 0.5, P_UCUZ["var+1"], None, ("düşüş var" if dus else "düşüş yok"), (1.10 if dk < 45 else SABIT_ALT_3)   # YAMA18
'''),
     ('''            if iki and dus and dk < 60:
                cl, grup = [(sk + 0.5, .94)], "düşüş var"
            elif iki and dus and dk < 75:
                cl, grup = [(sk + 0.5, .85)], "düşüş var 60+"
''', '''            if iki and dus and dk < 70:                                # YAMA18: 70'e kadar tek kural, alt oran 1.08 (%98-100)
                cl, grup, sabit = [(sk + 0.5, .94)], "düşüş var", SABIT_ALT_3
''')]
for a, b in R:
    assert s.count(a) == 1, ("bulunamadı", a[:70])
    s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA18: ucuz dakikaya göre alt oran]', 1)
open(p, "w").write(s)
print("YAMA18 OK")
