"""YAMA16 (21.12 kullanıcı): İddaa Sinyal kuponları +1 GOL (Üst skor+0.5), tek şart Volkano oranı ≥ 1.08 (Ucuz güç 3+ gibi).
Eskiden: Üst skor+1.5 (+2 gol), alt oran vergiyle p=0.85 -> 1.21, yedek +3 gol. Sinyal seçimi (tip='ana', dk<31) DEĞİŞMEDİ."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA16" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '''        out.append({"key": key, "t": te, "mac": mac, "g1": g1, "g2": g2, "cz": g1 + g2 + 1.5, "sanal_oran": None, "st": t, "dk": dk,
                    "iid": iid, "kaynak": "iddaa_sinyal", "p": P_ID["+2"], "yp": P_ID["+3"]})'''
b = '''        out.append({"key": key, "t": te, "mac": mac, "g1": g1, "g2": g2, "cz": g1 + g2 + 0.5, "sanal_oran": None, "st": t, "dk": dk,   # YAMA16: +1 gol
                    "iid": iid, "kaynak": "iddaa_sinyal", "p": 0.93, "yp": None, "sabit_alt": SABIT_ALT_3})'''
assert s.count(a) == 1, "iddaa kupon satırı yok"
assert "SABIT_ALT_3" in s, "YAMA15 yok"
s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA16: iddaa sinyal +1 gol, alt oran 1.08]', 1)
open(p, "w").write(s)
print("YAMA16 OK")
