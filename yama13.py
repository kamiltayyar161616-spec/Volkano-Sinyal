"""YAMA13 (20.12 kullanıcı onaylı): düşen oranla kabul YOK + ret sonrası hızlı tekrar.
 - AcceptPriceChanges False: Volkano oran düştüyse reddeder (Biu Chun 1.45 -> 1.12 kabulü bir daha olmaz).
   Her gönderimde oran gönderimden hemen önce yeniden okunur (_sec_tavan zaten her denemede taze okur).
   Geri almak için kod değiştirmeden: touch /root/volkano-bot/KABUL_DEGISIM  (dosya varsa eski davranış: değişikliği kabul et)
 - RED_BEKLE 20 -> 4 sn (Volkano gol tehlikesinde birkaç sn kilitliyor; açıldığı anı yakala) · en fazla RED_MAX gönderim (oran sınır altındayken bekleme sayılmaz, 15 dk sabır aynı)
 - Kabul edilen oran alt sınırın altındaysa log'a UYARI"""
import re, sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA13" in s:
    print("zaten uygulanmış"); sys.exit(0)
R = [
 ('RED_BEKLE = 20         # Volkano reddederse bu kadar sn sonra tekrar dene\n',
  'RED_BEKLE = 4          # YAMA13: 20 -> 4 sn (Volkano kilidi birkaç sn sürüyor)\nRED_MAX = 40           # YAMA13: en fazla bu kadar ret sonrası deneme\n'
  'KABUL_DOSYA = "/root/volkano-bot/KABUL_DEGISIM"   # YAMA13: bu dosya VARSA düşen oran da kabul edilir (eski davranış)\n'),
 ('"AcceptPriceChanges": True, "ClientFingerprint"', '"AcceptPriceChanges": os.path.exists(KABUL_DOSYA), "ClientFingerprint"'),
 ('    while not ok and sonuc.get("son_durum") == "Rejected" and time.time() < son:   # 19.12: skor aynıysa 15 dk vazgeçme\n',
  '    while not ok and sonuc.get("son_durum") == "Rejected" and time.time() < son and deneme < RED_MAX:   # 19.12/YAMA13\n'),
 ('    sonuc["deneme"] = deneme\n',
  '    sonuc["deneme"] = deneme\n'
  '    sonuc["kabul_ayar"] = g.get("AcceptPriceChanges")\n'
  '    ko = sonuc.get("kabul_oran")\n'
  '    if ok and ko and ko < kay["alt_oran"]:\n'
  '        log("UYARI", k["mac"], f"kabul oranı {ko} < alt sınır {kay[\'alt_oran\']} (gönderilen {kay.get(\'o\')})")\n'),
]
for a, b in R:
    assert s.count(a) == 1, ("bulunamadı", a[:70])
    s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA13: düşen oran kabul edilmez, ret sonrası 4 sn]', 1)
open(p, "w").write(s)
print("YAMA13 OK")
