"""YAMA43 (30.12): bekleme süresi devre arasını saymaz. Sinyal 16-45. dakikadaysa 30 dk'lık bekleme devre arasına denk gelir -> 18 dk (devre 15 + uzatma 3) eklenir.
Limit, tutar, strateji, sinyal seçimi DEĞİŞMEZ. Sorun olursa eski bot kendisi geri yüklenir."""
import os, py_compile, re, shutil, subprocess, sys, time
P = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/vk_canli.py"; T = len(sys.argv) < 2; Y = "/root/vk_canli.yedek43" if T else P + ".y43"
s = open(P, encoding="utf-8").read()
if "YAMA43" in s: sys.exit("zaten kurulu")
m = re.findall(r'^( *)son, tavan = k\["t"\] \+ SABIR_SN, \{\}(.*)$', s, re.M)
if len(m) != 1: sys.exit(f"DUR: beklediğim satır {len(m)} kez var, hiçbir şey değişmedi")
s = re.sub(r'^( *)son, tavan = k\["t"\] \+ SABIR_SN, \{\}(.*)$', lambda x: f'{x[1]}son, tavan = k["t"] + SABIR_SN + (1080 if 15 < (k.get("dk") or 0) <= 45 else 0), {{}}   # YAMA43: devre arası sayılmaz (+18 dk){x[2]}', s, flags=re.M)
shutil.copy2(P, Y); open(P, "w", encoding="utf-8").write(s)
try: py_compile.compile(P, doraise=True)
except Exception as e: shutil.copy2(Y, P); sys.exit(f"derleme hatası, geri alındı: {e}")
if not T: sys.exit("deneme tamam")
t = time.strftime("%Y-%m-%d %H:%M:%S"); subprocess.run(["systemctl", "restart", "vk-canli"]); print("kuruldu, 28 sn kontrol..."); time.sleep(28)
d = subprocess.run(["systemctl", "is-active", "vk-canli"], capture_output=True, text=True).stdout.strip()
J = subprocess.run(["journalctl", "-u", "vk-canli", "--since", t, "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout
if d != "active" or "Traceback" in J or "AKIŞ bağlı" not in J:
    print(J[-1200:]); shutil.copy2(Y, P); subprocess.run(["systemctl", "restart", "vk-canli"]); sys.exit("SORUN VAR -> eski bot geri yüklendi")
print(J[-400:]); print("TAMAM · yedek", Y)
