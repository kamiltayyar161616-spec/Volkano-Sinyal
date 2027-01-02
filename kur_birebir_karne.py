"""Birebir sayfası: Karne alt sekmesi. Yalnız görünüm; kural, kasa, servis değişmez. Sayfa açılmazsa eski dosyalar geri döner."""
import os, py_compile, re, shutil, subprocess, sys, time, urllib.request
K, SHA, Y = "/root/Volkano-Sinyal", os.environ["SHA"], "/root/yedek_birebir_karne"; F = ["birebir_canli.py", "templates/birebir.html"]
os.makedirs(Y, exist_ok=True); [shutil.copy2(f"{K}/{f}", f"{Y}/{os.path.basename(f)}") for f in F]; ac = lambda u: urllib.request.urlopen(u, timeout=60).read()
V = {f: ac(f"https://raw.githubusercontent.com/kamiltayyar161616-spec/Volkano-Sinyal/{SHA}/{f}") for f in F}
for f, v in V.items(): open(f"{K}/{f}", "wb").write(v)
def geri(h): [shutil.copy2(f"{Y}/{os.path.basename(f)}", f"{K}/{f}") for f in F]; subprocess.run(["pm2", "restart", "volkano-sinyal"], capture_output=True); sys.exit(f"SORUN: {h}\neski haline döndü")
try: [py_compile.compile(f"{K}/{f}", doraise=True) for f in F[:1]]
except Exception as e: geri(str(e)[:200])
subprocess.run(["pm2", "restart", "volkano-sinyal"], capture_output=True); print("SAHA yeniden açılıyor...", flush=True); h = ""
for _ in range(18):
    time.sleep(10); h = ""
    for u in ("/birebir", "/birebir?sekme=tum", "/birebir?sekme=biten", "/birebir?sekme=karne"):
        try: t = ac("http://127.0.0.1:8080" + u).decode(); h = h or ("" if 'class="bb-t"' in t else f"{u}: " + re.sub(r"<[^>]+>", " ", t[t.find('class="bb-n"'):])[:150])
        except Exception as e: h = h or f"{u}: {str(e)[:120]}"
    if not h: break
if h: geri(h)
print("TAMAM · dört sayfa da açılıyor\nhttp://178.104.193.71:8080/birebir?sekme=karne")
