"""YAMA31 (25.12 kullanıcı): Volkano'da Üst çizgisi bulunamayınca sebebi loga yaz.
- Volkano'nun o an gösterdiği Toplam gol çizgileri ATLA nedenine eklenir.
- En düşük çizgi aranan çizginin üstündeyse (Volkano'da gol zaten atılmış, iddaa skoru geride) bu açıkça yazılır.
Bahis kuralları ve bekleme süresi DEĞİŞMEZ (bekleme zarar vermiyor; skor değişince zaten vazgeçiyor)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA31" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '''    if not x:
        return None, f"Üst {k['cz']:g} pazarı şu an yok/kapalı"'''
assert s.count(a) == 1, "pazar yok satırı bulunamadı"
b = '''    if not x:   # YAMA31: Volkano çizgilerini nedene yaz
        try:
            _czl = sorted(float(v) for v in (pz.get("18") or {}) if v not in (None, ""))
        except (TypeError, ValueError):
            _czl = []
        _czs = " ".join(f"{v:g}" for v in _czl) or "yok"
        if _czl and _czl[0] > float(k["cz"]):
            return None, f"Üst {k['cz']:g} yok — Volkano'da gol atılmış görünüyor (Volkano çizgileri: {_czs})"
        return None, f"Üst {k['cz']:g} pazarı şu an yok/kapalı (Volkano çizgileri: {_czs})"'''
s = s.replace(a, b, 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA31: pazar yoksa Volkano çizgileri logda]', 1)
open(p, "w").write(s)
print("YAMA31 OK")
