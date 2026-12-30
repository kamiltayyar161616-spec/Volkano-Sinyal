"""Açılış Oranları kurulumu: acilis_oran.py + templates/acilis_oranlari.html + /acilis-oranlari rotası + menü + servis. Hata olursa eski app.py/base.html geri gelir."""
import os, py_compile, re, shutil, subprocess, sys, time, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal"); SHA = os.environ.get("SHA", ""); TEST = "test" in sys.argv; Y = os.environ.get("Y", "/root/yedek_acilis_oran")
A, B = f"{K}/app.py", f"{K}/templates/base.html"; os.makedirs(Y, exist_ok=True); sh = lambda *a: subprocess.run(a, capture_output=True, text=True)
if not TEST:
    for f in ("acilis_oran.py", "templates/acilis_oranlari.html"):
        b = urllib.request.urlopen(f"https://raw.githubusercontent.com/kamiltayyar161616-spec/Volkano-Sinyal/{SHA}/{f}", timeout=30).read(); open(f"{K}/{f}", "wb").write(b)
py_compile.compile(f"{K}/acilis_oran.py", doraise=True)
a, b = open(A, encoding="utf-8").read(), open(B, encoding="utf-8").read(); shutil.copy2(A, f"{Y}/app.py"); shutil.copy2(B, f"{Y}/base.html")
ROTA = '''@app.route("/acilis-oranlari")
def acilis_oranlari_page():
    """30.12 kullanıcı: Açılış Oranları — açılış oranına göre sanal tekli kuponlar (acilis_oran.py)"""
    try:
        import acilis_oran
        d = acilis_oran.sayfa(request.args.get("kasa"), request.args.get("sekme"))
    except Exception as ex:
        d = {"kasa": "ana", "sekme": "aktif", "hata": str(ex)[:200]}
    return render_template("acilis_oranlari.html", d=d, active_page="acilisoran")


'''
if '"/acilis-oranlari"' not in a:
    m = re.search(r'^@app\.route\("/(iddaa-uzlasi|uzlasi|iddaa-sinyal|noww)"\)', a, flags=re.M)
    if not m: sys.exit("DUR: app.py beklediğim gibi değil, hiçbir şey değişmedi")
    a = a[:m.start()] + ROTA + a[m.start():]
if 'href="/acilis-oranlari"' not in b:
    m = next((x for x in (re.search(rf'^([ \t]*)<a href="/{h}"[^\n]*\n', b, flags=re.M) for h in ("ucuz", "iddaa-sinyal", "patron")) if x), None)
    if not m: sys.exit("DUR: menü bulunamadı, hiçbir şey değişmedi")
    b = b[:m.end()] + m.group(1) + '<a href="/acilis-oranlari" class="{{ \'active\' if active_page == \'acilisoran\' else \'\' }}"><span class="ic">🏷️</span>Açılış Oranları</a>\n' + b[m.end():]
open(A, "w", encoding="utf-8").write(a); open(B, "w", encoding="utf-8").write(b)


def geri(n):
    shutil.copy2(f"{Y}/app.py", A); shutil.copy2(f"{Y}/base.html", B)
    if not TEST: sh("pm2", "restart", "volkano-sinyal")
    sys.exit(f"SORUN, eski haline döndü: {n}")


try: py_compile.compile(A, doraise=True)
except Exception as e: geri(e)
if TEST: sys.exit("test tamam")
open("/etc/systemd/system/acilis-oran.service", "w").write(f"[Unit]\nDescription=SAHA Acilis Oranlari - sanal tekli kuponlar\nAfter=network-online.target\n\n[Service]\nWorkingDirectory={K}\nExecStart=/usr/bin/python3 -u acilis_oran.py calis\nRestart=always\nRestartSec=20\n\n[Install]\nWantedBy=multi-user.target\n")
sh("systemctl", "daemon-reload"); sh("systemctl", "enable", "acilis-oran"); sh("systemctl", "restart", "acilis-oran"); sh("pm2", "restart", "volkano-sinyal"); print("kuruldu, sayfa ve servis kontrol ediliyor (en çok 2 dk)..."); ok = None
for _ in range(12):
    time.sleep(10)
    try:
        h = urllib.request.urlopen("http://127.0.0.1:8080/acilis-oranlari", timeout=20).read().decode()
        if "Açılış Oranları</h1>" in h and "0 geçmiş maç" not in h.replace("00 geçmiş", "").replace("10 geçmiş", ""): ok = "tam"; break
        ok = "acildi" if "ao-bar" in h else ok
    except Exception as e: hata = str(e)[:100]
if not ok: geri(hata)
print("servis:", sh("systemctl", "is-active", "acilis-oran").stdout.strip(), "· sayfa: açıldı"); print(sh("python3", f"{K}/acilis_oran.py", "rapor").stdout)
print(sh("journalctl", "-u", "acilis-oran", "-n", "4", "--no-pager", "-o", "cat").stdout[-500:]); print("ADRES: http://178.104.193.71:8080/acilis-oranlari")
