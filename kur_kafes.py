"""30.12 kullanıcı onayı "Kur": vk-kafes (yeni kayıt botu) + bekle-vk ve alt-vk canlı akışa geçer. Hepsi bahissiz. vk-canli'ye DOKUNMAZ."""
import os, py_compile, shutil, subprocess, sys, time
K, H = os.path.dirname(os.path.abspath(__file__)), "/root/Volkano-Sinyal"
if not os.path.exists(H + "/vk_akis.py"): sys.exit("KURULMADI: vk_akis.py yok (YAMA40 gerekli)")
F = ("vk_kafes.py", "bekle_vk.py", "alt_vk.py"); S = ("vk-kafes", "bekle-vk", "alt-vk")
for f in F: py_compile.compile(os.path.join(K, f), doraise=True)
Y = "/root/yedek_kafes"; os.makedirs(Y, exist_ok=True)
for f in F:
    if os.path.exists(f"{H}/{f}") and not os.path.exists(f"{Y}/{f}"): shutil.copy2(f"{H}/{f}", Y)
    shutil.copy(os.path.join(K, f), H)
shutil.copy(os.path.join(K, "vk-kafes.service"), "/etc/systemd/system/")
r = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout.strip()
t = time.strftime("%Y-%m-%d %H:%M:%S"); r("systemctl", "daemon-reload"); r("systemctl", "enable", "vk-kafes"); r("systemctl", "restart", *S)
print("yazıldı · yedek", Y, "· 100 sn bekleniyor...", flush=True); time.sleep(100); kotu = []
for s in S:
    J = r("journalctl", "-u", s, "--since", t, "--no-pager", "-o", "cat"); d = r("systemctl", "is-active", s)
    print(f"\n### {s}: {d}\n" + "\n".join(x[:230] for x in J.splitlines()[-6:]))
    if d != "active" or "Traceback" in J: kotu.append(s); print(J[-1200:])
print("\nSORUNLU:" if kotu else "\nTAMAM · üç kayıt botu da çalışıyor", *kotu)
print("canlı bot (dokunulmadı):", r("systemctl", "is-active", "vk-canli"))
