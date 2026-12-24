"""YAMA-AVCI-ORAN (24.12 kullanıcı): Avcı kuponları (1xBet kasası + Volkano kasası) SADECE oran < 3.50 iken açılır.
Veri: 3.50 altı her iki dönemde artıda (04.12 öncesi +%33, sonrası +%56; Volkano +4.34 €), 3.50+ 04.12 sonrası -%21 / Volkano -%40.
Sinyal (YAKALA) kuralı ve kayıt DEĞİŞMEZ — sadece kupon açma."""
import re, sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/avci.py"
s = open(p).read()
if "YAMA-AVCI-ORAN" in s:
    print("zaten uygulanmış"); sys.exit(0)
m = re.search(r"^KASA0, MIN_BAHIS, MAX_BAHIS, KELLY_PAY = .*$", s, flags=re.M)
assert m, "KASA0 satırı yok"
s = s[:m.end()] + "\nKUPON_MAX_ORAN = 3.50   # YAMA-AVCI-ORAN (24.12): kupon sadece oran < 3.50 (1xBet + Volkano)" + s[m.end():]
for fn in ("_bahis_ac", "_vk_bahis_ac"):
    pat = rf"^def {fn}\(c, mid, taraf, oran, p, now\):\n"
    assert len(re.findall(pat, s, flags=re.M)) == 1, f"{fn} yok"
    s = re.sub(pat, lambda x: x.group(0) + "    if oran is None or oran >= KUPON_MAX_ORAN:   # YAMA-AVCI-ORAN\n        return None\n", s, count=1, flags=re.M)
open(p, "w").write(s)
print("YAMA-AVCI-ORAN OK")
