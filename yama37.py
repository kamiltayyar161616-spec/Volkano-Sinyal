"""YAMA37 (29.12 kullanıcı onayı): STRATEJİ +1.5 ÜST. Her sinyal: çizgi = sinyal anındaki toplam gol + 1.5 (tek çizgi, yedek yok).
Alt oran = geçmiş '+2 gol' oranından %12 vergi sonrası %10 kâr (g2_oran.py, 29.12):
  iddaa sinyal  0-30 1.30 · 46-60 2.13 · 61-75 2.70 · (31-45 OYNAMAZ)
  ucuz güç 2    0-30 1.47 · 31-45 1.91 · 46-60 2.05 · 61-75 2.24
  ucuz güç 3+   0-30 1.70 · 31-45 1.88 · 46-60 1.86 · 61-75 2.05
  75' sonrası, güç 1 ve tablo dışı: OYNAMAZ (alt sınır 99 -> ATLA).
Skor bir gol değişse de aynı çizgide denemeye devam eder (_skor_ayni bu sinyallerde engellemez); Volkano'da çizgi kalkınca YAMA36 ile bırakır."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA37" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = 'k = dict(k, cizgi=k.get("cizgi") or [(k["cz"], k.get("p"))]'
assert s.count(a) == 1, f"oyna giriş satırı {s.count(a)} yerde"
i = s.index(a); bas = s.rfind("\n", 0, i) + 1; girinti = s[bas:i]
s = s[:bas] + girinti + "k = _g2_ayar(k)   # YAMA37: +1.5 Üst stratejisi\n" + s[bas:]
a = "def _pin_adil(k, cz):"
assert s.count(a) == 1, "_pin_adil yok"
f = '''_skor_ayni_eski = _skor_ayni


def _skor_ayni(k):   # YAMA37: +1.5 sinyallerinde skor değişimi engel değil (çizgi sabit; Volkano'da kalkınca YAMA36 bırakır)
    return True if k.get("g2mod") else _skor_ayni_eski(k)


G2_TABLO = {"iddaa": ((31, 1.30, .87), (46, None, None), (61, 2.13, .55), (76, 2.70, .44)),
            "2": ((31, 1.47, .78), (46, 1.91, .61), (61, 2.05, .57), (76, 2.24, .53)),
            "3": ((31, 1.70, .68), (46, 1.88, .62), (61, 1.86, .63), (76, 2.05, .57))}


def _g2_ayar(k):
    """YAMA37: sinyali +1.5 Üst'e çevir; tablo dışıysa alt sınır 99 (oynamaz, ATLA)"""
    import re as _re
    kay = str(k.get("kaynak") or "")
    m = _re.search(r"güç (\\d+)", kay)
    grp = "iddaa" if "iddaa" in kay else ("3" if m and int(m.group(1)) >= 3 else "2" if m and int(m.group(1)) == 2 else None)
    dk = k.get("dk") or 0
    alt, pp = None, None
    for ust, a_, p_ in (G2_TABLO.get(grp) or ()):
        if dk < ust:
            alt, pp = a_, p_; break
    cz = (k.get("g1") or 0) + (k.get("g2") or 0) + 1.5
    if not alt:
        return dict(k, cz=cz, p=0.5, yp=None, cizgi=[(cz, 0.5, 99.0)], sabit_alt=99.0, g2mod=True, g2_not="+1.5 tablosu dışı (dk/grup)")
    return dict(k, cz=cz, p=pp, yp=None, cizgi=[(cz, pp, alt)], sabit_alt=alt, g2mod=True)


def _pin_adil(k, cz):'''
s = s.replace(a, f, 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA37: +1.5 Üst stratejisi]', 1)
open(p, "w").write(s)
print("YAMA37 OK")
