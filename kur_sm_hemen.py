"""Smarkets: kupon sinyal gelir gelmez o anki Volkano oranıyla açılır (02.01 kullanıcı). Sayfa açılmazsa eski dosyalar geri döner."""
import os, py_compile, re, shutil, subprocess, sys, time, urllib.request
K, SHA, Y = "/root/Volkano-Sinyal", os.environ["SHA"], "/root/yedek_sm_hemen"; F = ["smarkets_takip.py", "templates/smarkets.html"]
os.makedirs(Y, exist_ok=True); [shutil.copy2(f"{K}/{f}", f"{Y}/{os.path.basename(f)}") for f in F]; ac = lambda u: urllib.request.urlopen(u, timeout=60).read()
V = {f: ac(f"https://raw.githubusercontent.com/kamiltayyar161616-spec/Volkano-Sinyal/{SHA}/{f}") for f in F}
for f, v in V.items(): open(f"{K}/{f}", "wb").write(v)
def geri(h): [shutil.copy2(f"{Y}/{os.path.basename(f)}", f"{K}/{f}") for f in F]; [subprocess.run(x, capture_output=True) for x in (["systemctl", "restart", "smarkets-takip"], ["pm2", "restart", "volkano-sinyal"])]; sys.exit(f"SORUN: {h}\neski haline döndü")
try: [py_compile.compile(f"{K}/{f}", doraise=True) for f in F[:1]]
except Exception as e: geri(str(e)[:200])
[subprocess.run(x, capture_output=True) for x in (["systemctl", "restart", "smarkets-takip"], ["pm2", "restart", "volkano-sinyal"])]; print("SAHA yeniden açılıyor...", flush=True); h = ""
for _ in range(18):
    time.sleep(10); h = ""
    for u in ("/smarkets", "/smarkets?sekme=biten", "/smarkets?sekme=karne"):
        try: t = ac("http://127.0.0.1:8080" + u).decode(); h = h or ("" if "Sanal kasa" in t and 'class="sk"' in t else f"{u}: " + re.sub(r"<[^>]+>", " ", t[t.find('class="bn"'):])[:150])
        except Exception as e: h = h or f"{u}: {str(e)[:120]}"
    if not h: break
if h: geri(h)
print("TAMAM · üç sayfa da açılıyor\nhttp://178.104.193.71:8080/smarkets")
print(subprocess.run("systemctl is-active smarkets-takip; journalctl -u smarkets-takip -n 8 --no-pager -o cat", shell=True, capture_output=True, text=True).stdout)
