"""YAMA54 (02.01 kullanıcı): PATRON > AVCI — SX Bet bir seçeneği %15+ düşürdüğü AN 1xBet ve Volkano'nun o anki oranıyla sanal kupon açılır. 1xBet'in %10 yüksek olması şartı KALKAR.
Kupon yarım Kelly, üst tutar sınırı YOK (1xBet'teki 500 TL kalkar), alt tutar aynı: 100 TL / 1 €. Kelly değer bulamazsa alt tutar oynanır. Kasalar, %15, 3 saat, tarama sıklığı aynı.
Volkano, 1xBet'te oran olmasa da açılır; oranı o an alınamazsa düşüş sürdükçe her taramada yeniden denenir.   geri almak: python3 yama54.py geri"""
import os, py_compile, re, shutil, subprocess, sys, time, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal"); Y = os.environ.get("YD", "/root/avci_yedek54"); A, T = K + "/avci.py", K + "/templates/patron.html"; DENE = "deneme" in sys.argv
pm = lambda: None if DENE else subprocess.run(["pm2", "restart", "volkano-sinyal"], capture_output=True)
def geri(h=""):
    shutil.copy2(Y + "/avci.py", A); shutil.copy2(Y + "/patron.html", T); pm(); sys.exit((f"SORUN: {h}\n" if h else "") + "eski haline döndü")
if "geri" in sys.argv: geri()
s, t = open(A, encoding="utf-8").read(), open(T, encoding="utf-8").read()
if "YAMA54" in s: sys.exit("zaten kurulu")
def deg(x, a, b, ad):
    if x.count(a) != 1: sys.exit(f"DUR: sunucudaki dosya beklediğim gibi değil, hiçbir şey değişmedi ({x.count(a)} kez: {ad})")
    return x.replace(a, b)
if "YAMA51" not in s and "YAMA50" not in s: sys.exit("DUR: Avcı SX Bet'li sürüm değil, hiçbir şey değişmedi")
s = deg(s, 'tutar = min(MAX_BAHIS, max(MIN_BAHIS, round(ks["serbest"] * f / 5) * 5))', 'tutar = max(MIN_BAHIS, round(ks["serbest"] * f / 5) * 5)   # YAMA54: üst sınır yok', "tutar")
s = deg(s, '''        if not xb or not xb["cur"][i]:
            continue
        fark = xb["cur"][i] / adil - 1
        if fark < FARK:
            continue
''', '''        try:                                   # YAMA54: düşüş yeter; Volkano 1xBet'i beklemez, oranı yoksa sonraki taramada yeniden denenir
            _vk_1xb(c, mid, ko, ev, dep, lig, i, ref, pin, adil, dusus, xb["cur"][i] if xb and xb["cur"][i] else "yok", now)
        except Exception as ex:
            _vk_hata.append(f"{ev}-{dep}: {type(ex).__name__} {str(ex)[:80]}")
        if not xb or not xb["cur"][i]:
            continue
        fark = xb["cur"][i] / adil - 1         # YAMA54: 1xBet farkı şartı yok, sadece bilgi
''', "şart")
s = deg(s, '''        try:                                   # 04.12: aynı sinyal Volkano oranıyla (eski Volkano MS/ÇŞ/A/Ü tetikleri kapalı)
            _vk_1xb(c, mid, ko, ev, dep, lig, i, ref, pin, adil, dusus, xb["cur"][i], now)
        except Exception as ex:
            _vk_hata.append(f"{ev}-{dep}: {type(ex).__name__} {str(ex)[:80]}")
''', "", "eski Volkano çağrısı")
for a, b in ((r"<div class=\"section-sub\">🎯 <b>Sert Düşüş Avcısı</b>.*?</div>", "<div class=\"section-sub\">🎯 <b>Sert Düşüş Avcısı</b>: SX Bet bir seçeneği %15+ düşürünce (açılış ile son 2 saatin en yükseğinden hangisi büyükse ona göre) o an 1xBet ve Volkano oranıyla sanal kupon açılır. Başka şart yok. Maça 3 saat kalan tüm maçlar 5 dk'da bir, %10+ düşenler her dakika izlenir.</div>"),
             (r"Her YAKALA sinyalinde o anki 1xBet oranıyla tek maç kupon \(sanal 5000₺ kasa, yarım Kelly, 100–500₺\)\.", "Her düşüşte o anki 1xBet oranıyla tek maç kupon (sanal 5000₺ kasa, yarım Kelly, en az 100₺, üst sınır yok). Oran değerli değilse en az tutar oynanır."),
             (r"1xBet bölümünde <b>YAKALA</b> veren her sinyalin aynısı \(aynı maç, MS aynı taraf\) o anki <b>Volkano oranıyla</b> oynanır\. Volkano farkı şartı yok\.", "SX Bet %15+ düşürünce aynı seçenek o anki <b>Volkano oranıyla</b> hemen oynanır. Volkano farkı şartı yok."),
             (r"1xBet farkı <b>\+%\{\{ \(100 \* s\.fark\)\|round\|int \}\}</b>", "1xBet farkı <b>{{ '%+d'|format((100 * s.fark)|round|int) }}%</b>")):
    t, n = re.subn(a, lambda m: b, t, flags=re.S)
    if n != 1: sys.exit(f"DUR: sayfa dosyası beklediğim gibi değil, hiçbir şey değişmedi ({n} kez: {a[:40]})")
s = s.replace("SINYAL_DUSUS =", "# YAMA54: 1xBet farkı şartı yok, üst tutar yok\nSINYAL_DUSUS =", 1)
os.makedirs(Y, exist_ok=True); shutil.copy2(A, Y + "/avci.py"); shutil.copy2(T, Y + "/patron.html"); open(A, "w", encoding="utf-8").write(s); open(T, "w", encoding="utf-8").write(t)
try: py_compile.compile(A, doraise=True)
except Exception as e: geri(str(e)[:200])
if DENE: sys.exit("deneme tamam")
print("SAHA yeniden açılıyor (1-2 dk)...", flush=True); pm(); h = ""
for _ in range(15):
    time.sleep(10)
    try: g = urllib.request.urlopen("http://127.0.0.1:8080/patron?sekme=avci", timeout=40).read().decode(); h = "" if "Başka şart yok" in g else "sayfa yeni hali göstermiyor"
    except Exception as e: h = str(e)[:100]
    if not h: break
if h: geri(h)
print("TAMAM · Avcı: SX Bet %15+ düşünce 1xBet ve Volkano kuponu hemen açılır · yedek", Y, "\nhttp://178.104.193.71:8080/patron?sekme=avci  (ilk tarama yaklaşık 3 dk sonra)")
