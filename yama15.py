"""YAMA15 (20.12 kullanıcı): Ucuz güç 3+ sinyaller GELDİĞİ ANDA oynanır — tek şart Volkano oranı ≥ SABIT_ALT_3 (1.08).
RİSKLİ / dakika / grup (düşüş var-yok, HIZLI, GOLLÜ) filtreleri ve 'geç kalınca şimdiki adil oran' kuralı 3+ için KALDIRILDI.
Çizgi: skor + 0.5 (1 gol). Güç 2 ve İddaa Sinyal kuralları DEĞİŞMEDİ."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA15" in s:
    print("zaten uygulanmış"); sys.exit(0)
R = [
 ('TAZE_SN = 300 ', 'SABIT_ALT_3 = 1.08     # YAMA15 kullanıcı: güç 3+ tek şart Volkano oranı >= 1.08\nTAZE_SN = 300 '),
 ('''        if x["n"] >= 3:
            if .15 <= x["dmin"] < .20 and dk < 50 or dk >= 70:          # RİSKLİ / veri yok
                continue
            hizli = dk >= 50 or x["dmin"] >= .25
            if dus:
                cz, p, yp, grup = sk + 0.5, P_UCUZ["var+1"], (P_UCUZ["var+2"] if dk < 50 else None), "düşüş var"
            elif hizli:
                cz, p, yp, grup = sk + 0.5, P_UCUZ["hiz+1"], P_UCUZ["hiz+2"], "HIZLI düşüş yok"
            else:
                cz, p, yp, grup = sk + 0.5, P_UCUZ["gol+1"], P_UCUZ["gol+2"], "GOLLÜ düşüş yok"
            cl = None
''', '''        sabit = None
        if x["n"] >= 3:                                                # YAMA15: geldiği anda, tek şart oran >= SABIT_ALT_3
            cz, p, yp, grup, sabit = sk + 0.5, P_UCUZ["var+1"], None, ("düşüş var" if dus else "düşüş yok"), SABIT_ALT_3
            cl = [(cz, p)]
'''),
 ('''"kaynak": f"ucuz güç {x['n']} {grup}", "p": p, "yp": yp, "cizgi": cl})''',
  '''"kaynak": f"ucuz güç {x['n']} {grup}", "p": p, "yp": yp, "cizgi": cl, "sabit_alt": sabit})'''),
 ('''        if g and b["o"] >= min_oran(p):
            return g, b, cz, p
        y = f"oran {b['o']} < alt sınır {min_oran(p)}" if g else str(b)''',
  '''        lim = k.get("sabit_alt") or min_oran(p)                 # YAMA15
        if g and b["o"] >= lim:
            return g, b, cz, p
        y = f"oran {b['o']} < alt sınır {lim}" if g else str(b)'''),
 ('''    if time.time() - k["t"] > GEC_SN:
        a = _pin_adil(k, cz)''', '''    if time.time() - k["t"] > GEC_SN and not k.get("sabit_alt"):   # YAMA15: 3+ için şimdiki adil kuralı yok
        a = _pin_adil(k, cz)'''),
 ('''           "alt_oran": min_oran(k.get("p"))}''', '''           "alt_oran": k.get("sabit_alt") or min_oran(k.get("p"))}'''),
 ('''    kay.update(cz=cz, p=p, alt_oran=min_oran(p), yedek=cz != k["cz"], o=bilgi["o"], vk_mac=bilgi["vk_mac"])''',
  '''    kay.update(cz=cz, p=p, alt_oran=k.get("sabit_alt") or min_oran(p), yedek=cz != k["cz"], o=bilgi["o"], vk_mac=bilgi["vk_mac"])'''),
 ('''        kay.update(o=b2["o"], cz=cz2, p=p2, alt_oran=min_oran(p2), yedek=cz2 != k["cz"])''',
  '''        kay.update(o=b2["o"], cz=cz2, p=p2, alt_oran=k.get("sabit_alt") or min_oran(p2), yedek=cz2 != k["cz"])'''),
]
for a, b in R:
    assert s.count(a) == 1, ("bulunamadı", a[:80])
    s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA15: güç 3+ geldiği anda, alt oran 1.08]', 1)
open(p, "w").write(s)
print("YAMA15 OK")
