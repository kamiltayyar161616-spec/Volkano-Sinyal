"""02.01: acilis_sonuc.zip adresi bot kalkanına takıldı. YALNIZ o adres yüzünden yasaklanan IP'ler listeden çıkar, kalkanın kuralı değişmez. Sonuçlar .txt olarak yeniden verilir."""
import json, os, re, subprocess, time, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal"); C = os.environ.get("CIKTI", "/root/acilis_tarama"); F = K + "/data/yasak.json"; TEST = bool(os.environ.get("TEST")); pm = lambda x: None if TEST else subprocess.run(["pm2", x, "volkano-sinyal"], capture_output=True)
G = ("OZET.txt", "SBOBET.txt", "BETATHOME.txt", "GRUPLAR.csv", "ilerleme.txt"); y = K + "/static/acilis_sonuc.txt"; os.makedirs(K + "/static", exist_ok=True)
open(y, "w", encoding="utf-8-sig").write("\n".join(f"##### {f} #####\n" + (open(f"{C}/{f}", encoding="utf-8").read() if os.path.exists(f"{C}/{f}") else "(yok)") for f in G))
if os.path.exists(K + "/static/acilis_sonuc.zip"): os.remove(K + "/static/acilis_sonuc.zip")
pm("stop")
try: Y = json.load(open(F, encoding="utf-8")); S = [i for i, v in Y.items() if v.get("yol") == "/static/acilis_sonuc.zip"]; [Y.pop(i) for i in S]; open(F + ".tmp", "w", encoding="utf-8").write(json.dumps(Y, ensure_ascii=False, indent=1)); os.replace(F + ".tmp", F); print(f"yasağı kaldırılan: {len(S)} · listede kalan (gerçek saldırganlar): {len(Y)}")
finally: pm("start")
if TEST: raise SystemExit
print("SAHA yeniden açılıyor...", flush=True)
for _ in range(18):
    time.sleep(10)
    try: n = len(urllib.request.urlopen("http://127.0.0.1:8080/static/acilis_sonuc.txt", timeout=30).read()); print(f"TAMAM, dosya {n / 1e6:.1f} MB\nhttp://178.104.193.71:8080/static/acilis_sonuc.txt"); break
    except Exception as e: h = e
else: print("SAHA açılmadı, bu satırı Claude'a at:", h)
