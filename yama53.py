"""YAMA53 (01.01 kullanıcı): SAHA'da YALNIZ 9 şey kalır: PATRON (Avcı), Ucuz A/Ü, İddaa Sinyal, Açılış Oranları, Birebir, İY/MS iddaa–Volkano, TOTO, TOTO BÜLTEN, NowGoal, Sağlık.
Diğer sekmeler + yalnız onlara ait işler durur. Veriler SİLİNMEZ. Kalan sekmeyi/botu besleyen iş durdurulmaz.   python3 yama53.py   ·   geri almak: python3 yama53.py geri"""
import glob, os, py_compile, re, shutil, subprocess, sys, time, urllib.parse, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal"); Y = os.environ.get("YD", "/root/sekme_yedek53"); DENE = "deneme" in sys.argv
LOG = os.environ.get("LOGF", "/root/.pm2/logs/volkano-sinyal-error.log"); IB = os.environ.get("IB", "/root/iddaa-bot")
KAL = ["/patron", "/ucuz", "/iddaa-sinyal", "/acilis-oranlari", "/birebir", "/iyms-kars", "/toto", "/toto-bulten", "/nowgoal", "/saglik"]
ISLER = {"bingo": ["/bingo"], "vk_canli_skor": ["/bingo"], "iddaa_soket": ["/bingo"], "joe": ["/joe"], "kelly_tab": ["/kelly"], "gecpara": ["/kelly/gec-para"],
         "skor_tab": ["/skor", "/skor-ortak"], "skor_x": ["/skor-1x", "/skor-ortak"], "iyms_av": ["/iyms-av", "/iyms-ortak"], "tum_veri": ["/tum-veri"]}
F = ["app.py", "templates/base.html", "saglik.py", "durum_rapor.py"]
c = lambda *a, **k: subprocess.run(a, capture_output=True, text=True, **k)
oku = lambda f: open(f, encoding="utf-8", errors="ignore").read()
def dur(m): sys.exit(f"DUR: {m}. Hiçbir şey değişmedi, bu çıktıyı Claude'a at.")
def yukle(y):
    for f in F: shutil.copy2(f"{y}/{os.path.basename(f)}", f"{K}/{f}")
    if not DENE: c("crontab", y + "/crontab.txt")
def geri(h=""):
    yukle(Y)
    if not DENE: c("pm2", "restart", "volkano-sinyal")
    sys.exit((f"SORUN: {h}\n" if h else "") + "her şey eski haline döndü")
if "geri" in sys.argv: geri()
if "YAMA53" in oku(f"{K}/app.py"): sys.exit("zaten kurulu")
if "YAMA52" in oku(f"{K}/app.py"): yukle("/root/sekme_yedek52"); print("  (önceki yama geri alındı, yerine bu kuruluyor)")
A = {f: open(f"{K}/{f}", encoding="utf-8").read() for f in F}; cron = os.environ.get("CRON") or c("crontab", "-l").stdout

# sunucudaki başka bir program kaldırılacak bir sekmeyi okuyorsa o sekmenin işi DURDURULMAZ
GER = set()
try:
    with open(LOG, "rb") as fh: fh.seek(0, 2); fh.seek(max(0, fh.tell() - 1_500_000)); L = fh.read().decode("utf-8", "ignore")
except OSError: L = ""
for p in re.findall(r'127\.0\.0\.1 - - \[[^\]]*\] "GET (\S+) HTTP', L):
    p = re.sub(r"^/indir\?yol=", "", urllib.parse.unquote(p)).split("?")[0].split("&")[0]
    if p not in KAL: GER.add(p)
GER &= {y for v in ISLER.values() for y in v}

# parayla oynayan / çalışan servisler
if not DENE:
    for u in re.findall(r"^\s*(\S+\.service)", c("systemctl", "list-units", "--type=service", "--state=running", "--no-legend", "--plain").stdout, re.M):
        e = c("systemctl", "show", u, "-p", "ExecStart").stdout; e = (re.search(r"argv\[\]=([^;]*)", e) or [0, e])[1]
        if re.search(r"\b(bingo_gercek|volki)\.py", e): dur(f"{u} çalışıyor ve kaldırılacak sekmelere bağlı ({e.strip()})")
        if "vk_bot.py" in e:                                       # Değer 90 / Joe kuponlarını oynayan eski bot: parayla oynuyorsa dur, kuru moddaysa devam (servise dokunulmaz)
            import json
            R = [json.loads(x) for x in (oku("/root/volkano-bot/oynanan.jsonl") if os.path.exists("/root/volkano-bot/oynanan.jsonl") else "").splitlines() if x.startswith("{")]
            g = [x for x in R if x.get("durum") == "oynandi"]; son = f"son gerçek kupon {time.strftime('%d.%m %H:%M', time.gmtime(g[-1]['t'] + 10800))}, toplam {len(g)}" if g else "gerçek kupon yok"
            if re.search(r"vk_bot\.py\s+canli", e) and os.path.exists("/root/volkano-bot/CANLI"): dur(f"{u} GERÇEK PARA modunda, Değer 90 kuponlarını oynuyor ({son})")
            print(f"  {u}: gerçek para göndermiyor ({son}), engel değil, çalışmaya devam ediyor")
ps = os.environ.get("PS") or c("ps", "-eo", "args").stdout
IBF = {os.path.basename(f)[:-3]: oku(f) for f in glob.glob(IB + "/*.py")}
canli = {m for m in IBF if re.search(rf"\b{re.escape(m)}\.py", ps + "\n" + "\n".join(x for x in cron.splitlines() if not x.startswith("#"))) and m not in ("deger_tablo", "deger_tara")}
while True:                                                        # çalışanların içe aktardıkları da çalışıyor sayılır
    ek = {m for m in IBF if m not in canli and any(re.search(rf"^\s*(from {m} import|import [^\n#]*\b{m}\b)", IBF[x], re.M) for x in canli)}
    if not ek: break
    canli |= ek
DT = sorted(m for m in canli if re.search(r"deger_tablo\.json|deger_kayit\.jsonl", IBF[m]))

s, durdu, kaldi = A["app.py"], [], []
for m, yl in ISLER.items():
    if GER & set(yl): kaldi.append(m); continue
    s, k = re.subn(rf"^(\s+){m}\.start_background\(\)[^\n]*$", rf"\1pass   # YAMA53: {m} durduruldu", s, flags=re.M)
    if k: durdu.append(m)
s, k2 = re.subn(r"target=_background_loop\b", "target=_yama53_loop", s)
b = A["templates/base.html"]; nv = re.search(r'<nav class="topnav">.*?</nav>', b, re.S)
if not nv: dur("menü bulunamadı")
yeni = re.sub(r'^[ \t]*<a href="([^"?]+)[^"]*"[^\n]*</a>[ \t]*\n', lambda m: m[0] if m[1] in KAL else "", nv[0], flags=re.M)
eski_y = re.findall(r'href="([^"?]+)', nv[0]); kalan = re.findall(r'href="([^"?]+)', yeni); SIL = sorted({y for y in eski_y if y not in KAL})
if set(kalan) - set(KAL) or not {"/patron", "/ucuz", "/iddaa-sinyal", "/iyms-kars", "/toto", "/toto-bulten", "/nowgoal", "/saglik"} <= set(kalan): dur(f"menü beklediğim gibi değil: {kalan}")
b = b.replace(nv[0], yeni); YON = [y for y in SIL if y not in GER]
s, k3 = re.subn(r"^(app = Flask\(__name__\)[^\n]*\n)", lambda m: m[1] + f'''

@app.before_request
def _yama53():                                     # YAMA53: kaldırılan sekmeler PATRON'a gider
    if request.method == "GET" and request.path in {YON!r}:
        return redirect("/patron")


def _yama53_loop():                                # YAMA53: eski özet/Oracle hesapları yerine yalnız oran geçmişi (NowGoal–Volkano isim eşlemesi bunu okur)
    while True:
        try:
            record_odds_tracking()
        except Exception as e:
            print(f"[background] oran geçmişi hatası: {{e}}")
        time.sleep(RECORD_INTERVAL_SEC)

''', s, flags=re.M)
if (k2, k3) != (1, 1) or len(durdu) + len(kaldi) < 8: dur(f"app.py beklediğim gibi değil ({k2}/1, {k3}/1, {len(durdu)}+{len(kaldi)})")
g = re.sub(r'^[ \t]*\("(Joe Volkano oranları|SAHA maç skoru db' + ("" if DT else r'|Değer 90 tablosu|Değer taraması \(saatlik\)') + r')"[^\n]*\n', "", A["saglik.py"], flags=re.M)
d = re.sub(r"^SAYFALAR = \[.*?\]", "SAYFALAR = " + repr([y for y in kalan] + ["/patron?sekme=canli", "/patron?sekme=kupon", "/patron?sekme=avci"]).replace("\\", "\\\\"), A["durum_rapor.py"], count=1, flags=re.S | re.M)
yc = []
for x in cron.splitlines():
    if not x.startswith("#") and not DT:
        if "deger_tara.py" in x: x = "#YAMA53 " + x
        elif "deger_tablo.py" in x: x = re.sub(r";\s*(\S*python3?)\s+deger_tablo\.py[^;]*$", "", x); x = "#YAMA53 " + x if "deger_tablo.py" in x else x
    yc.append(x)
yc = "\n".join(yc) + "\n"
print("KALAN sekmeler   :", " ".join(kalan)); print(f"KALDIRILAN ({len(SIL)}):", " ".join(SIL)); print("DURAN işler      :", " ".join(durdu))
if kaldi: print("DURDURULMAYAN    :", " ".join(kaldi), "(sunucudaki başka bir program okuyor:", " ".join(sorted(GER)) + ")")
if kaldi and not DENE: print("   okuyan dosya  :", c("bash", "-c", r"grep -lE 'yol=/bingo|8080/bingo|yol=' /root/*.py /root/*/*.py /root/*/*.js /root/*.sh 2>/dev/null | grep -v yama | head -8").stdout.replace("\n", "  "))
if DT: print("Değer 90 tablosu DURMADI: çalışan program okuyor:", " ".join(DT))
os.makedirs(Y, exist_ok=True); [shutil.copy2(f"{K}/{f}", f"{Y}/{os.path.basename(f)}") for f in F]; open(Y + "/crontab.txt", "w").write(cron)
for f, t in zip(F, (s, b, g, d)): open(f"{K}/{f}", "w", encoding="utf-8").write(t)
try: [py_compile.compile(f"{K}/{f}", doraise=True) for f in F if f.endswith(".py")]
except Exception as e: geri("derleme " + str(e)[:200])
if DENE: print(yc); sys.exit("deneme tamam")
if c("crontab", "-", input=yc).returncode: geri("cron yazılamadı")
bel = lambda: int(re.search(r"MemAvailable:\s+(\d+)", oku("/proc/meminfo"))[1]) // 1024
m0 = bel(); c("pm2", "restart", "volkano-sinyal"); print("SAHA yeniden açılıyor, sayfalar tek tek deneniyor (2-5 dk)...", flush=True); time.sleep(25)
def sayfa(u, sn=150):
    try: r = urllib.request.urlopen("http://127.0.0.1:8080" + u, timeout=sn); return r.status, r.geturl(), r.read().decode("utf-8", "ignore")
    except Exception as e: return getattr(e, "code", 0), "", str(e)[:80]
for _ in range(12):
    if sayfa("/saglik", 30)[0] == 200: break
    time.sleep(10)
for u in kalan + ["/patron?sekme=avci"]:
    k, _, t = sayfa(u)
    if k != 200: time.sleep(20); k, _, t = sayfa(u)
    print(f"  {u}: {'çalışıyor' if k == 200 else f'cevap {k} {t[:80]}'}", flush=True)
    if k != 200: geri(f"{u} açılmadı ({k} {t[:80]})")
if YON and not sayfa(YON[-1])[1].endswith("/patron"): geri("kaldırılan sekme hâlâ açılıyor")
print("  botlar: " + " · ".join(f"{x} {c('systemctl', 'is-active', x).stdout.strip()}" for x in ("vk-canli", "kombi-bot", "birebir-canli", "birebir-takip")))
print(f"TAMAM · kullanılabilir bellek {m0} -> {bel()} MB · geri almak: python3 /root/yama53.py geri")
print("\nAYRI ÇALIŞAN SERVİSLER (hiçbirine dokunulmadı):")
for u in re.findall(r"^\s*(\S+\.service)", c("systemctl", "list-units", "--type=service", "--state=running", "--no-legend", "--plain").stdout, re.M):
    x = dict(l.split("=", 1) for l in c("systemctl", "show", u, "-p", "ExecStart", "-p", "MemoryCurrent").stdout.splitlines() if "=" in l); e = re.search(r"argv\[\]=([^;]*)", x.get("ExecStart", ""))
    if e and "/root" in e[1] + c("systemctl", "show", u, "-p", "WorkingDirectory").stdout: mb = x.get("MemoryCurrent", ""); print(f"  {u[:-8]:24}{int(mb) // 1048576 if mb.isdigit() else '?':>5} MB  {e[1].strip()[-60:]}")
