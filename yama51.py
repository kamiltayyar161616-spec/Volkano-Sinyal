"""YAMA51 = YAMA50 + 3.50 oran sınırı kalkar + eski kuponlar silinir (YAMA50 kurulu olsa da olmasa da çalışır)
YAMA50 (01.01.2027, kullanıcı): PATRON > AVCI — düşüş ölçüsü Pinnacle yerine SX Bet; 1xBet ve Volkano kasaları sıfırdan başlar (eski sinyal ve kuponlar silinir).
  python3 yama51.py 15      (SX en az %15 düşünce)   ·   python3 yama51.py 25
Değişmeyenler: 1xBet adilden %10+ yüksek, Volkano 1xBet sinyaliyle birlikte, yarım Kelly, 5000 TL / 100 €, maça en çok 3 saat, 5 dk tarama, hareketlide 1 dk."""
import os, py_compile, re, shutil, sqlite3, subprocess, sys, time, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal"); Y = os.environ.get("YD", "/root/avci_yedek51"); A, T, D = K + "/avci.py", K + "/templates/patron.html", K + "/data/avci/avci.db"; DENE = "deneme" in sys.argv
if len(sys.argv) < 2 or sys.argv[1] not in ("15", "25"): sys.exit("Düşüş sınırını yaz: python3 yama51.py 15   ya da   python3 yama51.py 25")
E = int(sys.argv[1]); s = open(A, encoding="utf-8").read(); t = open(T, encoding="utf-8").read()
if "YAMA51" in s: sys.exit("zaten kurulu")
VAR = "YAMA50" in s


def deg(x, a, b, ad):
    if x.count(a) != 1: sys.exit(f"DUR: sunucudaki dosya beklediğim gibi değil, hiçbir şey değişmedi ({x.count(a)} kez: {ad})")
    return x.replace(a, b)


if VAR:
    s, n = re.subn(r"^SINYAL_DUSUS = [\d.]+", f"SINYAL_DUSUS = {E / 100}", s, flags=re.M)
    if n != 1: sys.exit("DUR: düşüş satırı bulunamadı, hiçbir şey değişmedi")
    i = t.find("{% if d.sekme == 'avci' %}"); j = t.find("<script>", i); t = t[:i] + re.sub(r"%(15|25)\+", f"%{E}+", t[i:j]) + t[j:]
else:
    s = deg(s, "SINYAL_DUSUS = 0.25", f"SINYAL_DUSUS = {E / 100}   # YAMA50: SX Bet düşüşü", "düşüş")
    s = deg(s, 'pin = next((b for b in B if b["name"] == "Pinnacle"), None)', '''pin = next((b for b in B if b["name"] == "SX Bet"), None)      # YAMA50: ölçü SX Bet
    tam = lambda o: bool(o) and all(x and x > 1 for x in o) and .94 < sum(1 / x for x in o) < 1.45
    if pin and not tam(pin["cur"]):
        pin = None                       # SX'te para yoksa oran bozuk görünür: o okuma sayılmaz
    elif pin and not tam(pin["open"]):
        pin = dict(pin, open=pin["cur"])''', "büro")
    s = deg(s, 'ac = f"1xBet sinyali (1xBet {xbo}) · Pinnacle MS', 'ac = f"1xBet sinyali (1xBet {xbo}) · SX Bet MS', "açıklama"); s = deg(s, "· Pinnacle'lı {n_pin}", "· SX Bet'li {n_pin}", "günlük")
    i = t.find("{% if d.sekme == 'avci' %}"); j = t.find("<script>", i)
    if i < 0 or j < 0: sys.exit("DUR: sayfa dosyası beklediğim gibi değil, hiçbir şey değişmedi")
    b = t[i:j].replace("Pinnacle", "SX Bet").replace("%25+", f"%{E}+").replace("04.12'de sıfırlandı", "01.01.2027'de sıfırlandı"); t = t[:i] + b + t[j:]
s = re.sub(r"^KUPON_MAX_ORAN = .*$", "KUPON_MAX_ORAN = 1e9   # YAMA51: oran sınırı yok", s, flags=re.M)
s = s.replace('SINYAL_DUSUS =', '# YAMA51\nSINYAL_DUSUS =', 1)
if not os.path.exists(D): sys.exit("DUR: avcı veritabanı yok: " + D)
pm = lambda k: None if DENE else subprocess.run(["pm2", k, "volkano-sinyal"], capture_output=True)
os.makedirs(Y, exist_ok=True); shutil.copy2(A, Y + "/avci.py"); shutil.copy2(T, Y + "/patron.html"); print("SAHA kısa süre duruyor..."); pm("stop"); time.sleep(0 if DENE else 3)
x = sqlite3.connect(D, timeout=60); z = sqlite3.connect(Y + "/avci.db"); x.backup(z); z.close()


def geri(h):
    pm("stop"); shutil.copy2(Y + "/avci.py", A); shutil.copy2(Y + "/patron.html", T)
    for u in ("-wal", "-shm"):
        if os.path.exists(D + u): os.remove(D + u)
    shutil.copy2(Y + "/avci.db", D); pm("start"); sys.exit(f"SORUN, her şey eski haline döndü: {h}")


try:
    x.isolation_level = None; x.execute("BEGIN IMMEDIATE"); x.execute("DROP INDEX IF EXISTS snap_mid")
    for (ad,) in x.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():      # eski sinyal + kuponlar (önceki arşivler dahil)
        if re.match(r"(vk_)?(sinyal|bahis|kontrol)_", ad): x.execute(f"DROP TABLE {ad}")
    for ad in ("sinyal", "bahis", "vk_sinyal", "vk_bahis", "vk_kontrol"):
        if x.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (ad,)).fetchone(): print(f"  {ad}: {x.execute(f'DELETE FROM {ad}').rowcount} kayıt silindi")
    if not VAR:                                                                                     # eski Pinnacle oran kayıtları SX'e karışmasın
        q = x.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='snap'").fetchone()
        if q: x.execute("ALTER TABLE snap RENAME TO snap_pinnacle_0101"); x.execute(q[0])
    x.execute("CREATE INDEX snap_mid ON snap(mid, at)"); x.execute("COMMIT"); x.close()
    open(A, "w", encoding="utf-8").write(s); open(T, "w", encoding="utf-8").write(t); py_compile.compile(A, doraise=True)
except Exception as e: geri(repr(e)[:200])
if DENE: sys.exit("deneme tamam")
pm("start"); print("kuruldu, SAHA açılıyor (1-2 dk)..."); ok, h = False, ""
for _ in range(12):
    time.sleep(10)
    try: g = urllib.request.urlopen("http://127.0.0.1:8080/patron?sekme=avci", timeout=25); g = g.read().decode(); ok = "SX Bet – 1xBet" in g; h = "sayfa yeni hali göstermiyor"
    except Exception as e: h = str(e)[:100]
    if ok: break
if not ok: geri(h)
print(f"TAMAM · SX %{E}+ düşüş · kasalar 5000 TL ve 100 € · yedek {Y}\nSayfa: http://178.104.193.71:8080/patron?sekme=avci   (ilk tarama yaklaşık 3 dk sonra)")
