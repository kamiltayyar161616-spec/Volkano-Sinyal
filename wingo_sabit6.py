"""WINGO-SABIT6 (24.12 kullanıcı): Kesin 6-E kuponu artık SABİT 6 sayı oynar: 32, 38, 39, 40, 46, 47
(52 bin çekiliş analizi: öğrenmede 35 topta en sık çıkan 6 — testte 6/6 %14.8, vergi sonrası geri dönüş %102.8).
Diğer kuponlar/motorlar değişmez; sadece kayda geçmeden önce certain6e üzerine yazılır. Ekranda etiket 'Sabit 6 (E)'."""
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/wingo-oracle/scraper.js"
s = open(p).read()
if "WINGO-SABIT6" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = "console.log('DEBUG certain6b:',"
assert s.count(a) == 1, f"DEBUG satırı sayısı {s.count(a)}"
i = s.index(a)
bas = s.rfind("\n", 0, i) + 1
girinti = s[bas:i]
s = s[:bas] + girinti + "pred.certain6e = [32, 38, 39, 40, 46, 47];   // WINGO-SABIT6 (24.12): E kuponu sabit 6 sayı\n" + s[bas:]
b = "label:'Kesin 6-E'"
if s.count(b) == 1:
    s = s.replace(b, "label:'Sabit 6 (E)'")
open(p, "w").write(s)
print("WINGO-SABIT6 OK")
