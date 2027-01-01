"""Smarkets sekmesi + smarkets-takip servisi kurulumu (sanal, bahis yok): smarkets_takip.py + şablon + /smarkets + menü. Hata olursa eski hale döner.   geri almak: python3 kur_smarkets.py geri"""
import os, py_compile, re, shutil, subprocess, sys, time, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal"); SHA = os.environ.get("SHA", ""); TEST = "test" in sys.argv; Y = os.environ.get("Y", "/root/yedek_smarkets"); sh = lambda *a: subprocess.run(a, capture_output=True, text=True)
A, B = f"{K}/app.py", f"{K}/templates/base.html"
def geri(n=""):
    shutil.copy2(f"{Y}/app.py", A); shutil.copy2(f"{Y}/base.html", B)
    if not TEST: sh("systemctl", "disable", "--now", "smarkets-takip"); sh("pm2", "restart", "volkano-sinyal")
    sys.exit((f"SORUN: {n}\n" if n else "") + "her şey eski haline döndü")
if "geri" in sys.argv: geri()
if not TEST:
    for f in ("smarkets_takip.py", "templates/smarkets.html"): open(f"{K}/{f}", "wb").write(urllib.request.urlopen(f"https://raw.githubusercontent.com/kamiltayyar161616-spec/Volkano-Sinyal/{SHA}/{f}", timeout=30).read())
py_compile.compile(f"{K}/smarkets_takip.py", doraise=True)
a, b = open(A, encoding="utf-8").read(), open(B, encoding="utf-8").read()
if '"/smarkets"' in a and 'href="/smarkets"' in b and not TEST: print("sekme zaten var, dosyalar yenilendi")
else:
    m = re.search(r'^@app\.route\("/iddaa-sinyal"\)', a, flags=re.M); n = re.search(r'^([ \t]*)<a href="/birebir"[^\n]*\n', b, flags=re.M)
    if not m or not n: sys.exit("DUR: app.py ya da menü beklediğim gibi değil, hiçbir şey değişmedi")
    os.makedirs(Y, exist_ok=True); shutil.copy2(A, f"{Y}/app.py"); shutil.copy2(B, f"{Y}/base.html")
    a = a[:m.start()] + '''@app.route("/smarkets")
def smarkets_page():
    """02.01 kullanıcı: Smarkets favori düşüşü sanal kuponları (smarkets_takip.py, sadece okur)"""
    try:
        import smarkets_takip
        d = smarkets_takip.sayfa()
    except Exception as ex:
        d = {"hata": str(ex)[:200]}
    return render_template("smarkets.html", d=d, active_page="smarkets")


''' + a[m.start():]
    b = b[:n.end()] + n[1] + '<a href="/smarkets" class="{{ \'active\' if active_page == \'smarkets\' else \'\' }}"><span class="ic">💹</span>Smarkets</a>\n' + b[n.end():]
    open(A, "w", encoding="utf-8").write(a); open(B, "w", encoding="utf-8").write(b)
try: py_compile.compile(A, doraise=True)
except Exception as e: geri(str(e)[:200])
if TEST: sys.exit("test tamam")
open("/etc/systemd/system/smarkets-takip.service", "w").write(f"[Unit]\nDescription=Smarkets takip (sanal)\nAfter=network-online.target\n\n[Service]\nWorkingDirectory={K}\nExecStart=/usr/bin/python3 -u smarkets_takip.py calis\nRestart=always\nRestartSec=30\nNice=10\n\n[Install]\nWantedBy=multi-user.target\n")
sh("systemctl", "daemon-reload"); sh("systemctl", "enable", "smarkets-takip"); sh("systemctl", "restart", "smarkets-takip"); sh("pm2", "restart", "volkano-sinyal"); print("SAHA yeniden açılıyor...", flush=True); ok = False; h = "sayfa açılmadı"
for _ in range(18):
    time.sleep(10)
    try: t = urllib.request.urlopen("http://127.0.0.1:8080/smarkets", timeout=40).read().decode(); ok = "Sanal kasa" in t; h = re.sub(r"<[^>]+>", " ", t[t.find('class="bn"'):])[:200]
    except Exception as e: h = str(e)[:150]
    if ok: break
if not ok: geri(h)
print(sh("/usr/bin/python3", f"{K}/smarkets_takip.py").stdout); print(sh("journalctl", "-u", "smarkets-takip", "-n", "5", "--no-pager", "-o", "cat").stdout[-600:]); print("smarkets-takip:", sh("systemctl", "is-active", "smarkets-takip").stdout.strip(), "· basket-bot:", sh("systemctl", "is-active", "basket-bot").stdout.strip(), "· vk-canli:", sh("systemctl", "is-active", "vk-canli").stdout.strip(), "· kombi-bot:", sh("systemctl", "is-active", "kombi-bot").stdout.strip()); print("TAMAM · http://178.104.193.71:8080/smarkets")
