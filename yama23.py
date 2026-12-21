"""YAMA23 (21.12 kullanıcı): sabır 15 dk -> 30 dk (skor değişmediği sürece oran sınıra gelince oyna).
Güvenlik: sabit alt oranlı kuponlarda (Ucuz güç 2/3+, İddaa Sinyal) sinyalden 15 dk SONRA oran sınırı yetmez —
Volkano oranı ŞİMDİKİ Pinnacle adil oranının vergili başa başının da üstünde olmalı (gol gelmeden geçen süre ihtimali düşürür).
(Kullanıcının 19.12 kuralı: 'oynayacağı zamanki duruma göre adil oranın üstündeyse oynasın'.)"""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA23" in s:
    print("zaten uygulanmış"); sys.exit(0)
R = [("SABIR_SN = 900 ", "SABIR_SN = 1800  # YAMA23: 30 dk "),
     ('if time.time() - k["t"] > GEC_SN and not k.get("sabit_alt"):',
      'if time.time() - k["t"] > (900 if k.get("sabit_alt") else GEC_SN):   # YAMA23: sabit alt oranlılarda 15 dk sonra şimdiki adil oran şartı')]
for a, b in R:
    assert s.count(a) == 1, ("yok", a[:50])
    s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA23: sabır 30 dk, 15 dk sonra adil oran]', 1)
open(p, "w").write(s)
print("YAMA23 OK")
