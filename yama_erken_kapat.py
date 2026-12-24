"""YAMA-ERKEN-KAPAT (24.12 kullanıcı): erken uyarı (güç 2 yaklaşma) + ERKEN-DBG kapatıldı — 4 günde 0 uyarı (2 çizgi aynı anda hiç yaklaşmıyor).
Sadece iki çağrı satırı yorum yapılır; fonksiyonlar ve 'erken' tablosu yerinde kalır (geri almak kolay). Sinyal/sıcak tarama değişmez."""
import re, sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
if "YAMA-ERKEN-KAPAT" in s:
    print("zaten uygulanmış"); sys.exit(0)
for pat in (r"^( *)(_guvenli\(erken_izle, .*)$", r"^( *)(_guvenli\(erken_dok, .*)$"):
    m = re.findall(pat, s, flags=re.M)
    assert len(m) == 1, f"satır sayısı {len(m)}: {pat}"
    s = re.sub(pat, r"\1pass  # YAMA-ERKEN-KAPAT: \2", s, flags=re.M)
open(p, "w").write(s)
print("YAMA-ERKEN-KAPAT OK")
