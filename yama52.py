"""YAMA52 (01.01 kullanıcı): SAHA'dan Joe, Bingo, Değer 90, Kelly, Oracle/Oracle-3/Oracle-9/Çift Tavan ve Strateji kaldırılır. TOTO ve TOTO BÜLTEN kalır.
Sekme + arkadaki iş durur; veriler SİLİNMEZ; diğer sekmelerin/botların kullandığı parçalar (dosyalar) yerinde kalır.   python3 yama52.py   ·   geri almak: python3 yama52.py geri"""
import os, py_compile, re, shutil, subprocess, sys, time, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal"); Y = os.environ.get("YD", "/root/sekme_yedek52"); DENE = "deneme" in sys.argv; c = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
F = ["app.py", "templates/base.html", "saglik.py", "durum_rapor.py"]; YOL = ["/joe", "/bingo", "/deger", "/kelly", "/oracle", "/oracle3", "/oracle9", "/oracle-cift-tavan", "/strateji"]; oku = lambda f: open(f"{K}/{f}", encoding="utf-8").read()
def geri(h=""):
    for f in F: shutil.copy2(f"{Y}/{os.path.basename(f)}", f"{K}/{f}")
    if not DENE: c("crontab", Y + "/crontab.txt"); c("pm2", "restart", "volkano-sinyal")
    sys.exit((f"SORUN: {h}\n" if h else "") + "her şey eski haline döndü")
if "geri" in sys.argv: geri()
A = {f: oku(f) for f in F}; cron = os.environ.get("CRON") or c("crontab", "-l").stdout
if "YAMA52" in A["app.py"]: sys.exit("zaten kurulu")
if not DENE:                                                       # bu işlere bağlı, parayla oynayan servis varsa dokunma
    for u in re.findall(r"^\s*(\S+\.service)", c("systemctl", "list-units", "--type=service", "--state=running", "--no-legend", "--plain").stdout, re.M):
        e = c("systemctl", "show", u, "-p", "ExecStart").stdout
        if re.search(r"\b(vk_bot|bingo_gercek|volki)\.py", e): sys.exit(f"DUR: {u} çalışıyor ve kaldırılacak sekmelere bağlı. Hiçbir şey değişmedi, bu satırı Claude'a at.")
    for f in sorted(os.listdir("/root/iddaa-bot")):
        if f.endswith(".py") and f != "deger_tablo.py" and "deger_tablo.json" in open("/root/iddaa-bot/" + f, encoding="utf-8", errors="ignore").read(): print("  not: deger_tablo.json'u okuyan iddaa-bot dosyası:", f)
s = A["app.py"]; n = 0
for m in ("joe", "bingo", "kelly_tab"):
    s, k = re.subn(rf"^(\s+){m}\.start_background\(\)[^\n]*$", rf"\1pass   # YAMA52: {m} durduruldu", s, flags=re.M); n += k
s, k2 = re.subn(r"^(\s+)if (now - last_oracle_cache >= ORACLE_CACHE_INTERVAL_SEC:)", r"\1if False and \2   # YAMA52: Oracle durduruldu", s, flags=re.M)
s, k3 = re.subn(r"^(app = Flask\(__name__\)[^\n]*\n)", lambda m: m[1] + f'''

@app.before_request
def _yama52():                                     # YAMA52: kaldırılan sekmeler
    if any(request.path == y or request.path.startswith(y + "/") for y in {YOL!r}) or request.path.startswith("/oracle-tahminler"):
        return redirect("/patron")


''', s, flags=re.M)
if (n, k2, k3) != (3, 1, 1): sys.exit(f"DUR: app.py beklediğim gibi değil ({n}/3, {k2}/1, {k3}/1). Hiçbir şey değişmedi, bu satırı Claude'a at.")
b, top = A["templates/base.html"], 0
for y in YOL: b, k = re.subn(rf'^[ \t]*<a href="{re.escape(y)}"[^\n]*</a>[ \t]*\n', "", b, flags=re.M); top += k; print(f"  sekme {y}: {'kaldırıldı' if k else 'menüde zaten yok'}")
if top < 5: sys.exit("DUR: menü dosyası beklediğim gibi değil. Hiçbir şey değişmedi, bu çıktıyı Claude'a at.")
g = re.sub(r'^[ \t]*\("(Değer 90 tablosu|Değer taraması \(saatlik\)|Joe Volkano oranları)"[^\n]*\n', "", A["saglik.py"], flags=re.M); d = A["durum_rapor.py"]
for y in (*YOL, "/kelly/gec-para"): d = re.sub(rf'"{re.escape(y)}",\s*', "", d); d = re.sub(rf',\s*"{re.escape(y)}"(?=\])', "", d)
yc = [];
for x in cron.splitlines():
    if x.startswith("#"): yc.append(x); continue
    if "deger_tara.py" in x: x = "#YAMA52 " + x
    elif "deger_tablo.py" in x: x = re.sub(r";\s*(\S*python3?)\s+deger_tablo\.py[^;]*$", "", x); x = "#YAMA52 " + x if "deger_tablo.py" in x else x
    yc.append(x)
yc = "\n".join(yc) + "\n"; os.makedirs(Y, exist_ok=True); [shutil.copy2(f"{K}/{f}", f"{Y}/{os.path.basename(f)}") for f in F]; open(Y + "/crontab.txt", "w").write(cron)
for f, t in zip(F, (s, b, g, d)): open(f"{K}/{f}", "w", encoding="utf-8").write(t)
try: [py_compile.compile(f"{K}/{f}", doraise=True) for f in F if f.endswith(".py")]
except Exception as e: geri("derleme " + str(e)[:200])
if DENE: print(yc); sys.exit("deneme tamam")
if c("crontab", "-", input=yc).returncode: geri("cron yazılamadı")
bel = lambda: int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())[1]) // 1024; m0 = bel(); c("pm2", "restart", "volkano-sinyal"); print("SAHA yeniden açılıyor, sayfalar tek tek kontrol ediliyor (2-5 dk)...", flush=True); time.sleep(25)
def sayfa(u, sn=150):
    try: r = urllib.request.urlopen("http://127.0.0.1:8080" + u, timeout=sn); return r.status, r.geturl(), r.read().decode("utf-8", "ignore")
    except Exception as e: return getattr(e, "code", 0), "", str(e)[:80]
for _ in range(12):
    if sayfa("/patron", 30)[0] == 200: break
    time.sleep(10)
for u in ("/patron", "/patron?sekme=avci", "/ucuz", "/iddaa-sinyal", "/acilis-oranlari", "/birebir", "/iyms-kars", "/toto", "/toto-bulten"):
    k, _, t = sayfa(u); print(f"  {u}: {'çalışıyor' if k == 200 else f'cevap {k} {t[:80]}'}", flush=True)
    if k != 200 and not (k == 404 and u in ("/acilis-oranlari", "/birebir")): geri(f"{u} açılmadı ({k} {t[:80]})")
if not sayfa("/joe")[1].endswith("/patron"): geri("kaldırılan sekme hâlâ açılıyor")
print("  botlar: " + " · ".join(f"{x} {c('systemctl', 'is-active', x).stdout.strip()}" for x in ("vk-canli", "kombi-bot", "birebir-canli", "birebir-takip"))); print(f"TAMAM · kullanılabilir bellek {m0} -> {bel()} MB · yedek {Y} · geri almak: python3 /root/yama52.py geri")
