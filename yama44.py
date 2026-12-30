"""YAMA44 (30.12, kullanıcı onayı "Yap evet kalıcı çözüm lazım"): nowgoal.py lig taraması — Toto bülteninde NowGoal eşi bulunamamış maç varsa,
o saatte (±5 dk) oynanan maçlar lig/kupa fark etmeden TOTO_WINDOW_D (9) gün önceden eklenir. Başka hiçbir şey değişmez."""
import os, py_compile, shutil, subprocess, sys, time, urllib.request
F = os.environ.get("F", "/root/Volkano-Sinyal/nowgoal.py"); Y = os.environ.get("Y", "/root/nowgoal.yedek44"); s = open(F, encoding="utf-8").read()
if "YAMA44" in s: sys.exit("zaten kurulu")
D = [("            toto_lid = set()\n        c.close()\n    lo, hi = now",
      "            toto_lid = set()\n        c.close()\n"
      "    toto_t = []              # YAMA44: Toto bülteninde eşi bulunamamış maçların saatleri (Süper Kupa gibi ilk kez çıkan kupalar)\n"
      "    try:\n"
      "        for h in H:\n"
      "            for m in h.get(\"maclar\", []):\n"
      "                z = (m.get(\"iddaa\") or {}).get(\"tarih\")\n"
      "                if z and not m.get(\"mid\"):\n"
      "                    z = datetime.fromisoformat(str(z).replace(\"Z\", \"+00:00\"))\n"
      "                    toto_t.append(z if z.tzinfo else z.replace(tzinfo=timezone(timedelta(hours=3))))\n"
      "    except Exception:\n"
      "        pass\n"
      "    lo, hi = now"),
     ("                if not (lo <= ko <= hl):\n                    continue\n",
      "                if not (lo <= ko <= hl) and not (now < ko <= hi_toto and any(abs(ko - z) <= timedelta(minutes=5) for z in toto_t)):          # YAMA44\n                    continue\n")]
for a, b in D:
    if s.count(a) != 1: sys.exit(f"DUR: sunucudaki dosya beklediğim gibi değil, hiçbir şey değişmedi ({s.count(a)} kez: {a.strip()[:40]!r})")
    s = s.replace(a, b)
shutil.copy2(F, Y); open(F, "w", encoding="utf-8").write(s)
try: py_compile.compile(F, doraise=True)
except Exception as e: shutil.copy2(Y, F); sys.exit(f"derleme hatası, geri alındı: {e}")
if "deneme" in sys.argv: sys.exit("deneme tamam")
subprocess.run(["pm2", "restart", "volkano-sinyal"], capture_output=True); print("kuruldu, SAHA açılıyor..."); ok = False
for _ in range(9):
    time.sleep(10)
    try: ok = urllib.request.urlopen("http://127.0.0.1:8080/toto-bulten", timeout=20).status == 200
    except Exception as e: h = str(e)[:80]
    if ok: break
if not ok: shutil.copy2(Y, F); subprocess.run(["pm2", "restart", "volkano-sinyal"], capture_output=True); sys.exit(f"SORUN: eski dosyaya dönüldü ({h})")
print("TAMAM · yedek", Y)
