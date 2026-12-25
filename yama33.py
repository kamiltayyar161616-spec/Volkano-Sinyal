"""YAMA33 (25.12 kullanıcı: "%10 oranların altına oynamasın, zarar edecek hareket istemiyorum"):
DIREKT modunda alt oran sınırı (%10 kâr seviyesi) ve 60 sn sonrası şimdiki adil oran kontrolü GERİ GELİR.
DIREKT'te kalan: skor değişti diye vazgeçmez + oran değişikliğini kabul ederek gönderir."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA33" in s:
    print("zaten uygulanmış"); sys.exit(0)
assert "YAMA32" in s, "önce YAMA32"
import re
s2, n = re.subn(r'\n( +)if os\.path\.exists\(DIREKT\):   # YAMA32\n +lim = 1\.01', '', s)
assert n == 1, "lim satırı yok"
s = s2
a = '    if not os.path.exists(DIREKT) and time.time() - k["t"] > (900 if k.get("sabit_alt") else GEC_SN):   # YAMA32'
assert s.count(a) == 1, "adil satırı yok"
s = s.replace(a, '    if time.time() - k["t"] > (900 if k.get("sabit_alt") else GEC_SN):   # YAMA33: adil kontrol DIREKT\'te de var')
s = s.replace('# YAMA32: bu dosya VARSA alt oran/skor/adil kontrolü yok, direkt oynar', '# YAMA32/33: bu dosya VARSA skor değişse de dener + oran değişikliği kabul (alt oran ve adil kontrol AÇIK)')
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA33: DIREKT\'te alt oran %10 kâr korunur]', 1)
open(p, "w").write(s)
print("YAMA33 OK")
