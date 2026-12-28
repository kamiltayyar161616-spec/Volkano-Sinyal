"""29.12 kullanıcı: ARB Gel Gel Volkano kuponları KAPALI (kasa 100 € → −3.68 €, 116 kupon ROI −%21.5).
Sinyal kaydı ve karne devam eder; açık kuponlar normal sonuçlanır; yeni kupon açılmaz (durum 'kupon kapalı')."""
import sys
p = "/root/Volkano-Sinyal/arb_para.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "GELGEL_KAPALI" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = 'durum = "açık" if f > 0 else "değer yok"'
assert s.count(a) == 1, "kupon satırı bulunamadı"
s = s.replace(a, 'durum = "kupon kapalı"   # GELGEL_KAPALI 29.12: kullanıcı kuponları kapattı (eski: "açık" if f > 0 else "değer yok")')
open(p, "w").write(s)
print("GEL GEL kuponları kapatıldı")
