"""BasketOracle kart: 1XBET ↔ MODEL tablosunda 'Ev kapatır %60' yerine açık ifade: 'Ev 6+ farkla kazanır %60'.
Kullanım: python3 bk_kart_yama3.py /root/sofa-proxy/templates/index.html   (parça bulunamazsa hiçbir şey değişmez)"""
import shutil
import sys
import time

p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "bk1xbet-yama3" in s:
    print("zaten uygulanmış"); sys.exit(0)
A = "`Ev ${mh}${pm!=null?`<br>Ev kapatır %${Math.round(pm*100)}`:''}`"
B = ("`Ev ${mh}${pm!=null?`<br>${L<0 ? `Ev ${Number.isInteger(L) ? -L+1 : Math.ceil(-L)}+ farkla kazanır`"
     " : (L>0 ? `Ev kazanır ya da en çok ${Number.isInteger(L) ? L-1 : Math.floor(L)} farkla kaybeder` : 'Ev kazanır')}"
     " %${Math.round(pm*100)}`:''}` /* bk1xbet-yama3 */")
if s.count(A) != 1:
    print("DEĞİŞİKLİK YAPILMADI: parça bulunamadı"); sys.exit(1)
s = s.replace(A, B)
yedek = p + time.strftime(".bak_%m%d%H%M")
shutil.copy(p, yedek)
open(p, "w", encoding="utf-8").write(s)
print("tamam, yedek:", yedek)
