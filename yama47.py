"""YAMA47 (30.12, kullanıcı "Hatalı olanı düzelt"): ucuz güç 2 alt sınırları, botun OYNAMADIĞI güç 2 sinyalleri de sayılarak hesaplanmıştı.
Sadece oynanan güç 2'lerden (başa baş + %10): 0-30 dk 1.60 -> 1.43 (143 maç, %80), 31-45 dk 2.16 -> 1.63 (24 maç, %71). Başka hiçbir şey değişmez."""
import os, py_compile, shutil, subprocess, sys, time
F = os.environ.get("F", "/root/Volkano-Sinyal/vk_canli.py"); Y = os.environ.get("Y", "/root/vk_canli.yedek47"); s = open(F, encoding="utf-8").read()
A, B = "'2': ((31, 1.6, 0.72), (46, 2.16, 0.55),", "'2': ((31, 1.43, 0.8), (46, 1.63, 0.71),"
if B in s: sys.exit("zaten kurulu")
if s.count(A) != 1: sys.exit("DUR: beklediğim satır yok, hiçbir şey değişmedi")
shutil.copy2(F, Y); open(F, "w", encoding="utf-8").write(s.replace(A, B))
try: py_compile.compile(F, doraise=True)
except Exception as e: shutil.copy2(Y, F); sys.exit(f"derleme hatası, geri alındı: {e}")
if "deneme" in sys.argv: sys.exit("deneme tamam")
t = time.strftime("%Y-%m-%d %H:%M:%S"); subprocess.run(["systemctl", "restart", "vk-canli"]); print("kuruldu, 40 sn kontrol...", flush=True); time.sleep(40)
c = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout
J = c("journalctl", "-u", "vk-canli", "--since", t, "--no-pager", "-o", "cat")
if c("systemctl", "is-active", "vk-canli").strip() != "active" or "Traceback" in J or "AKIŞ bağlı" not in J or "devam hatası" in J:
    print(J[-1200:]); shutil.copy2(Y, F); subprocess.run(["systemctl", "restart", "vk-canli"]); sys.exit("SORUN VAR -> eski bot geri yüklendi")
print("\n".join(x[:200] for x in J[-1200:].split("\n"))); print("TAMAM · yedek", Y)
