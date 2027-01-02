"""02.01 kontrol: kombi bot neden 5'li kupon yapmadı, canlı bot neden oynamadı. SADECE OKUR, kupon göndermez, hiçbir şeyi değiştirmez."""
import collections, json, math, os, re, subprocess, sys, time
sys.path[:0] = ["/root", "/root/Volkano-Sinyal"]; os.chdir("/root/Volkano-Sinyal")
c = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout
import sqlite3, kombi_bot as B
sa = B.sa; now = time.time(); print("SAAT", sa(now), "· kombi-bot", c("systemctl", "is-active", "kombi-bot").strip(), "· vk-canli", c("systemctl", "is-active", "vk-canli").strip())
print("\n### 1 KOMBİ BOT KAYDI"); print("\n".join(x[:400] for x in c("journalctl", "-u", "kombi-bot", "--since", "2027-01-01 19:30", "--no-pager", "-o", "cat").strip().split("\n")[-22:]))
S = B.son_hal(); kul = {a["iid"] for x in S.values() if x["durum"] != "ret" for a in x["ayak"]}
d = sqlite3.connect("file:data/acilis_oran_birebir.db?mode=ro", uri=True); d.row_factory = sqlite3.Row
g0 = (int(now) + 10800 - 21600) // 86400 * 86400 - 10800 + 21600; A = d.execute("SELECT * FROM kupon WHERE kasa='ana' AND ko >= ? ORDER BY ko, id", (g0,)).fetchall(); M = {}
for r in A: M.setdefault(r["iid"], []).append(r)
print(f"\n### 2 ANA LİSTE: bugün ve sonrası {len(M)} maç, {len(A)} kupon")
n = collections.Counter(); od_ = []
for iid, R in M.items():
    r = max(R, key=lambda q: q["tut"] / q["n"]); bas = r["ko"] < now + 300; kl = iid in kul
    if kl: n["dün oynanan kuponlarda"] += 1; ek = "KULLANILDI"
    elif bas: n["başlamış/başlamak üzere, oynanmadı"] += 1; ek = "başladı, oynanmadı"
    else:
        od, b = B.oku(r); n["oynanabilir" if od else "Volkano oranı okunamadı"] += 1; ek = f"Volkano {od:.2f}" if od else "OKUNAMADI: " + str(b)
        if od: od_.append((r["ko"], od))
    print(f"  {sa(r['ko'])} {r['mac'].replace('|', ' - ')[:42]:42} {r['sec']:5} listede {r['oran']:.2f} · listeye giriş {sa(min(q['t'] for q in R))} · {ek}")
print("  ÖZET:", dict(n))
print("\n### 3 CANLI BOT, 29.12'den beri gün gün"); J = c("journalctl", "-u", "vk-canli", "--since", "2026-12-29", "--no-pager", "-o", "cat").split("\n"); T = collections.defaultdict(collections.Counter)
for x in J:
    m = re.match(r"(\d\d\.\d\d) \d\d:\d\d:\d\d (OYNANDI|ATLA|RED|HATA)\b(.*)", x)
    if not m: continue
    k = m[2] if m[2] != "ATLA" else "çizgi yok" if "gol atılmış" in x or "pazarı" in x else "oran düşük" if "alt sınır" in x and "99.0" not in x else "kapalı dakika" if "99.0" in x else "maç bulunamadı" if "bulunamadı" in x else "skor değişti" if "skor" in x else "diğer"; T[m[1]][k] += 1
for g, x in sorted(T.items(), key=lambda z: z[0][3:] + z[0][:2] if z[0][3:] != "01" else "13" + z[0][:2]): print(" ", g, dict(x))
print("  son oynananlar / retler:"); [print("   ", x[:260]) for x in [x for x in J if re.search(r" (OYNANDI|RED|HATA) ", x)][-8:]]
print("  bugün 17:00'dan beri:"); [print("   ", x[:230]) for x in [x for x in J if x.startswith("02.01 1") and x[6:8] >= "14"][-25:]]
print("\n### 4 VOLKANO'DA BULUNAMAYAN MAÇLAR")
try:
    import iyms_kars as IK; v, fx = IK._vk_fx(); print("  Volkano listesi", len(fx or []), "maç")
    for k in ("dubai", "ain", "dhafra", "ajman", "pontardawe", "llanelli", "wealdstone"):
        print("  ", k, "->", [f"{f.get('ev')} - {f.get('dep')} {str(f.get('baslama'))[:16]}" for f in fx or [] if re.search(rf"\b{k}", f"{f.get('ev')} {f.get('dep')}".lower())][:4] or "yok")
except Exception as e: print("  okunamadı", repr(e)[:150])
