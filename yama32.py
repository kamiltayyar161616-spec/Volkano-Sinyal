"""YAMA32 (25.12 kullanıcı: "direkt kuponu oynasın, riskleri ben alıyorum"): DIREKT modu.
/root/volkano-bot/DIREKT dosyası VARSA:
  - alt oran sınırı yok (Volkano'daki oran ne ise oynar, >1.01)
  - 60 sn sonrası 'şimdiki adil oran' / tavan kontrolü yok
  - skor değişti diye vazgeçmez (bekleme ve ret döngüsünde)
  - Volkano'ya 'oran değişikliğini kabul et' ile gönderir
Sinyal başına tek bahis kuralı aynen kalır. Kapatmak: rm /root/volkano-bot/DIREKT"""
import re, sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA32" in s:
    print("zaten uygulanmış"); sys.exit(0)

a = 'KABUL_DOSYA = "/root/volkano-bot/KABUL_DEGISIM"'
assert s.count(a) == 1, "KABUL_DOSYA yok"
s = s.replace(a, 'DIREKT = "/root/volkano-bot/DIREKT"   # YAMA32: bu dosya VARSA alt oran/skor/adil kontrolü yok, direkt oynar\n' + a, 1)

a = '"AcceptPriceChanges": os.path.exists(KABUL_DOSYA)'
assert s.count(a) == 1, "AcceptPriceChanges yok"
s = s.replace(a, '"AcceptPriceChanges": os.path.exists(KABUL_DOSYA) or os.path.exists(DIREKT)', 1)

m = re.search(r'^( +)lim = \(x_\[2\] if len\(x_\) > 2 else None\) or k\.get\("sabit_alt"\) or min_oran\(p\).*$', s, re.M)
assert m and len(re.findall(r'lim = \(x_\[2\] if len\(x_\) > 2', s)) == 1, "lim satırı yok"
s = s[:m.end()] + "\n" + m.group(1) + "if os.path.exists(DIREKT):   # YAMA32\n" + m.group(1) + "    lim = 1.01" + s[m.end():]

a = '    if time.time() - k["t"] > (900 if k.get("sabit_alt") else GEC_SN):'
assert s.count(a) == 1, "adil kontrol satırı yok"
s = s.replace(a, '    if not os.path.exists(DIREKT) and time.time() - k["t"] > (900 if k.get("sabit_alt") else GEC_SN):   # YAMA32', 1)

n = s.count("if not _skor_ayni(k):")
assert n == 2, f"skor kontrolü {n} yerde"
s = s.replace("if not _skor_ayni(k):", "if not _skor_ayni(k) and not os.path.exists(DIREKT):   # YAMA32")

s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA32: DIREKT modu]', 1)
open(p, "w").write(s)
print("YAMA32 OK")
