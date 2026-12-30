"""YAMA41 (30.12): YAMA40 düzeltmesi. 1) kupondaki seçenek adı eski haliyle 'Over' gider (akış Karadağca 'Više' yazıyor)
2) sinyali olan maçta canlı akışın tam listesi 10 sn'de bir yenilenir. Limit, tutar, strateji DEĞİŞMEZ."""
import os, py_compile, shutil, subprocess, sys, time
K = os.path.dirname(os.path.abspath(__file__)); T = len(sys.argv) < 2
P = "/root/Volkano-Sinyal/vk_canli.py" if T else sys.argv[1]; H = os.path.join(os.path.dirname(P), "vk_akis.py")
s = open(P, encoding="utf-8").read()
if "YAMA41" in s:
    sys.exit("zaten kurulu")
a = '''if v is not None}, "od": od, "s": st}\n'''
if s.count(a) != 1:
    sys.exit("DEĞİŞİKLİK YAPILMADI, parça bulunamadı")
s = s.replace(a, '''if v is not None}, "od": od, "s": st, "n": (p.get("b") or {}).get("n") or t.capitalize()}   # YAMA41\n''')
Y = P + ".yama41_deneme"; open(Y, "w", encoding="utf-8").write(s)
py_compile.compile(Y, doraise=True); py_compile.compile(os.path.join(K, "vk_akis.py"), doraise=True)
E = "/root/yedek41" if T else os.path.dirname(P) + "/yedek41"; os.makedirs(E, exist_ok=True)
shutil.copy2(P, E); shutil.copy2(H, E); shutil.copy(os.path.join(K, "vk_akis.py"), H); os.replace(Y, P)
print("YAMA41 yazıldı · yedek", E)
if T:
    t = time.strftime("%Y-%m-%d %H:%M:%S"); subprocess.run(["systemctl", "restart", "vk-canli"]); time.sleep(28)
    dur = subprocess.run(["systemctl", "is-active", "vk-canli"], capture_output=True, text=True).stdout.strip()
    J = subprocess.run(["journalctl", "-u", "vk-canli", "--since", t, "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout
    if dur != "active" or "Traceback" in J or "AKIŞ bağlı" not in J:
        print(J[-1500:]); shutil.copy2(E + "/vk_canli.py", P); shutil.copy2(E + "/vk_akis.py", H); subprocess.run(["systemctl", "restart", "vk-canli"])
        sys.exit("SORUN VAR -> YAMA40 hali geri yüklendi")
    print(J[-500:]); print("TAMAM · YAMA41 çalışıyor")
