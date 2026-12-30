"""YAMA45 (30.12, kullanıcı: "Pinnacle ne ... başabaşın üzerine %10 kâr olacak şekilde oynasın"): vk_canli.py _sec_tavan içindeki geç kalma şartları
(Pinnacle adil oranı, ilk oranın %15 üstü) devre dışı. Alt sınırlar, bekleme süresi, tutar aynı kalır."""
import os, py_compile, re, shutil, subprocess, sys, time
F = os.environ.get("F", "/root/Volkano-Sinyal/vk_canli.py"); Y = os.environ.get("Y", "/root/vk_canli.yedek45"); s = open(F, encoding="utf-8").read()
if "YAMA45" in s: sys.exit("zaten kurulu")
L = s.split("\n"); d = [i for i, x in enumerate(L) if x.startswith("def _sec_tavan(")]
son = next((i for i in range(d[0] + 1, len(L)) if L[i].startswith("def ")), len(L)) if len(d) == 1 else 0
y = [i for i in range(d[0], son) if re.fullmatch(r"    g, b, cz, p = _sec\(k\)\s*", L[i])] if son else []
if len(y) != 1 or "alt sınır {lim}" not in s: sys.exit("DUR: dosya beklediğim gibi değil, hiçbir şey değişmedi")
L.insert(y[0] + 1, "    return g, b, cz, p   # YAMA45: tek şart alt sınır (başa baş + %10); Pinnacle ve ilk oran tavanı kullanılmaz")
shutil.copy2(F, Y); open(F, "w", encoding="utf-8").write("\n".join(L))
try: py_compile.compile(F, doraise=True)
except Exception as e: shutil.copy2(Y, F); sys.exit(f"derleme hatası, geri alındı: {e}")
if "deneme" in sys.argv: sys.exit("deneme tamam")
c = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout; g = lambda n: "\n".join(x[:200] for x in c("journalctl", "-u", "vk-canli", "-n", str(n), "--no-pager", "-o", "cat").split("\n"))
print("--- yeniden başlamadan önceki son satırlar"); print(g(6))
c("systemctl", "restart", "vk-canli"); print("bot açılıyor (40 sn)...", flush=True); time.sleep(40); h = g(6)
if c("systemctl", "is-active", "vk-canli").strip() != "active" or "Traceback" in h: shutil.copy2(Y, F); c("systemctl", "restart", "vk-canli"); sys.exit("SORUN, eski dosyaya dönüldü:\n" + h)
print("--- şimdi"); print(h); print("TAMAM · yedek", Y)
