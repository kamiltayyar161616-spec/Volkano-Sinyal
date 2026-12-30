"""YAMA42 (30.12, kullanıcı onayı "Ekle"): iddaa_yuzde.py — maç sonucu oranı DEĞİŞTİĞİ dakika da kaydet (futbol + basket).
Eski kayıt temposu, yüzdeler, sonuçlar aynı kalır; iddaa'ya fazladan istek yok (bülten zaten dakikada bir çekiliyor). Hata olursa eski dosyaya döner."""
import os, py_compile, shutil, subprocess, sys, time
F = os.environ.get("F", "/root/Volkano-Sinyal/iddaa_yuzde.py"); Y = os.environ.get("Y", "/root/iddaa_yuzde.yedek42"); SV = ["iddaa-yuzde", "iddaa-yuzde-basket"]
s = open(F, encoding="utf-8").read()
if "YAMA42" in s: sys.exit("zaten kurulu")
D = [("SON, ILK = {}, {}\n", "SON, ILK = {}, {}\nMSO = {}      # YAMA42: maçın son görülen maç sonucu oranları\n"),
     ("        ilk = not son\n        if not ilk and now - son < ara - 30:\n            continue\n",
      "        ilk = not son\n"
      "        ms = tuple(o.get(\"odd\") for m in e.get(\"m\", []) if m.get(\"st\") == (1 if SPOR == \"futbol\" else 2) for o in m.get(\"o\", []))\n"
      "        degisti = bool(ms) and iid in MSO and MSO[iid] != ms          # YAMA42: oran değiştiği dakika kaydet\n"
      "        if ms:\n            MSO[iid] = ms\n"
      "        zamani = ilk or now - son >= ara - 30\n"
      "        if not zamani and not degisti:\n            continue\n"),
     ("        SON[iid] = now\n        n_yaz += 1\n", "        if zamani:          # YAMA42: değişim kaydı eski tempoyu kaydırmasın\n            SON[iid] = now\n        n_yaz += 1\n")]
for a, b in D:
    if s.count(a) != 1: sys.exit(f"DUR: sunucudaki dosya beklediğim gibi değil, hiçbir şey değişmedi ({a.strip()[:50]!r} {s.count(a)} kez)")
    s = s.replace(a, b)
shutil.copy2(F, Y); open(F, "w", encoding="utf-8").write(s)
try: py_compile.compile(F, doraise=True)
except Exception as e: shutil.copy2(Y, F); sys.exit(f"derleme hatası, geri alındı: {e}")
if "deneme" in sys.argv: sys.exit("deneme tamam")
for v in SV: subprocess.run(["systemctl", "restart", v])
print("kuruldu, 150 sn bekleyip kontrol ediyorum..."); time.sleep(150); iyi = True
for v in SV:
    a = subprocess.run(["systemctl", "is-active", v], capture_output=True, text=True).stdout.strip()
    j = subprocess.run(["journalctl", "-u", v, "--since", "-140 seconds", "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout
    print(v, a, "|", " // ".join(x for x in j.strip().splitlines()[-2:])[:260])
    if a != "active" or "Traceback" in j and "bülten" not in j: iyi = False
if not iyi:
    shutil.copy2(Y, F); [subprocess.run(["systemctl", "restart", v]) for v in SV]; print("SORUN: eski dosyaya dönüldü")
else: print("TAMAM · yedek", Y)
