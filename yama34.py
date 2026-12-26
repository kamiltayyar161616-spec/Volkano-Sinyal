"""YAMA34 (26.12): DIREKT modunda 'oran değişikliğini kabul et' KAPALI.
26.12: Volkano düşen oranı kabul etti -> alt sınırın altında bahisler (1.04-1.09; alt 1.08/1.17) ve 3 kayıp -1.50 €.
DIREKT'te kalan: skor değişse de denemeye devam. Oran değişikliği kabulü yalnız KABUL_DEGISIM dosyası varsa (eski davranış)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA34" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '"AcceptPriceChanges": os.path.exists(KABUL_DOSYA) or os.path.exists(DIREKT)'
assert s.count(a) == 1, "AcceptPriceChanges satırı yok"
s = s.replace(a, '"AcceptPriceChanges": os.path.exists(KABUL_DOSYA)', 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA34: DIREKT\'te oran değişikliği kabul yok]', 1)
open(p, "w").write(s)
print("YAMA34 OK")
