"""BasketOracle tarih sekmesi: 'Bugün 12/08' (ay/gün) yerine '08/12' (gün/ay).
Kullanım: python3 bk_kart_yama4.py /root/sofa-proxy/templates/index.html   (parça bulunamazsa hiçbir şey değişmez)"""
import shutil
import sys
import time

p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "bk-tarih-yama4" in s:
    print("zaten uygulanmış"); sys.exit(0)
A = "const subLabel  = isToday ? iso.slice(5).replace('-','/') : dayName;"
B = "const subLabel  = isToday ? iso.slice(8,10)+'/'+iso.slice(5,7) : dayName; /* bk-tarih-yama4 */"
if s.count(A) != 1:
    print("DEĞİŞİKLİK YAPILMADI: parça bulunamadı"); sys.exit(1)
s = s.replace(A, B)
yedek = p + time.strftime(".bak_%m%d%H%M")
shutil.copy(p, yedek)
open(p, "w", encoding="utf-8").write(s)
print("tamam, yedek:", yedek)
