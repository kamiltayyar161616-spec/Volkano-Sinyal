"""Birebir Değişim kurulumu: birebir_canli.py + templates/birebir.html + /birebir rotası + menü + servis. Hata olursa eski app.py/base.html geri gelir."""
import os, py_compile, re, shutil, subprocess, sys, time, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal"); SHA = os.environ.get("SHA", ""); TEST = "test" in sys.argv; Y = os.environ.get("Y", "/root/yedek_birebir")
A, B = f"{K}/app.py", f"{K}/templates/base.html"; os.makedirs(Y, exist_ok=True); sh = lambda *a: subprocess.run(a, capture_output=True, text=True)
if not TEST:
    for f in ("birebir_takip.py", "birebir_canli.py", "templates/birebir.html"):
        b = urllib.request.urlopen(f"https://raw.githubusercontent.com/kamiltayyar161616-spec/Volkano-Sinyal/{SHA}/{f}", timeout=30).read(); open(f"{K}/{f}", "wb").write(b)
py_compile.compile(f"{K}/birebir_canli.py", doraise=True)
a, b = open(A, encoding="utf-8").read(), open(B, encoding="utf-8").read(); shutil.copy2(A, f"{Y}/app.py"); shutil.copy2(B, f"{Y}/base.html")
ROTA = '''@app.route("/birebir")
def birebir_page():
    """31.12 kullanıcı: Birebir Değişim — ilk oran -> şimdiki oran, geçmişte aynı değişim (birebir_canli.py)"""
    try:
        import birebir_canli
        d = birebir_canli.sayfa(request.args.get("sekme"))
    except Exception as ex:
        d = {"sekme": "yuksek", "hata": str(ex)[:200]}
    return render_template("birebir.html", d=d, active_page="birebir")


'''
if '"/birebir"' not in a:
    m = re.search(r'^@app\.route\("/(iddaa-uzlasi|uzlasi|iddaa-sinyal|noww)"\)', a, flags=re.M)
    if not m: sys.exit("DUR: app.py beklediğim gibi değil, hiçbir şey değişmedi")
    a = a[:m.start()] + ROTA + a[m.start():]
if 'href="/birebir"' not in b:
    m = next((x for x in (re.search(rf'^([ \t]*)<a href="/{h}"[^\n]*\n', b, flags=re.M) for h in ("acilis-oranlari", "ucuz", "iddaa-sinyal", "patron")) if x), None)
    if not m: sys.exit("DUR: menü bulunamadı, hiçbir şey değişmedi")
    b = b[:m.end()] + m.group(1) + '<a href="/birebir" class="{{ \'active\' if active_page == \'birebir\' else \'\' }}"><span class="ic">🔁</span>Birebir</a>\n' + b[m.end():]
open(A, "w", encoding="utf-8").write(a); open(B, "w", encoding="utf-8").write(b)


def geri(n):
    shutil.copy2(f"{Y}/app.py", A); shutil.copy2(f"{Y}/base.html", B)
    if not TEST: sh("pm2", "restart", "volkano-sinyal")
    sys.exit(f"SORUN, eski haline döndü: {n}")


try: py_compile.compile(A, doraise=True)
except Exception as e: geri(e)
if TEST: sys.exit("test tamam")
open("/etc/systemd/system/birebir-canli.service", "w").write(f"[Unit]\nDescription=SAHA Birebir Degisim sayfasi\nAfter=network-online.target\n\n[Service]\nWorkingDirectory={K}\nExecStart=/usr/bin/python3 -u birebir_canli.py calis\nRestart=always\nRestartSec=20\nNice=10\n\n[Install]\nWantedBy=multi-user.target\n")
sh("systemctl", "daemon-reload"); sh("systemctl", "enable", "birebir-canli"); sh("systemctl", "restart", "birebir-canli"); sh("pm2", "restart", "volkano-sinyal"); print("kuruldu, geçmiş tablo hazırlanıyor (en çok 5 dk)...", flush=True); ok = None; hata = "sayfa açılmadı"
for _ in range(30):
    time.sleep(10)
    try:
        h = urllib.request.urlopen("http://127.0.0.1:8080/birebir?sekme=tum", timeout=20).read().decode()
        if 'class="bk"' in h: ok = "tam"; break
        ok = "acildi" if "Birebir Değişim</h1>" in h else ok
    except Exception as e: hata = str(e)[:100]
if not ok: geri(hata)
print(sh("journalctl", "-u", "birebir-canli", "-n", "6", "--no-pager", "-o", "cat").stdout[-700:]); print(sh("python3", f"{K}/birebir_canli.py", "rapor").stdout[:2500])
print("TAMAM" if ok == "tam" else "SAYFA AÇIK ama maç listesi henüz boş, çıktıyı at"); print("ADRES: http://178.104.193.71:8080/birebir")
