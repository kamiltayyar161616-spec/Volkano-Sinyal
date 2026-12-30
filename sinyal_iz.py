"""Bir maçta sinyal -> gol -> Volkano canlı oranı -> botun yaptığı, tek zaman çizgisinde. SADECE OKUR. python3 sinyal_iz.py Kalba"""
import json, sqlite3, subprocess, sys, time
q = sys.argv[1]; D = "/root/Volkano-Sinyal/data/"; Z = []; now = time.time(); bas = now - 86400
sa = lambda t: time.strftime("%H:%M:%S", time.gmtime(t + 10800))
def al(p, s, a=()):
    try: return sqlite3.connect(f"file:{D}{p}?mode=ro", uri=True, timeout=30).execute(s, a).fetchall()
    except Exception as e: print("okunamadı", p, str(e)[:70]); return []
I = set()
for t, i, m, dk, g1, g2, s in al("ucuz_bot.db", "SELECT t, iid, mac, dk, g1, g2, sinyal FROM iz WHERE mac LIKE ? AND t>?", (f"%{q}%", bas)): I.add(i); Z.append((t, f"SİNYAL   Ucuz {s} · {g1}-{g2} · {dk:.0f}'"))
for t, i, m, dk, g1, g2 in al("iddaa_sinyal.db", "SELECT COALESCE(t_ek,t), iid, mac, dk, g1, g2 FROM s WHERE tip='ana' AND mac LIKE ? AND t>?", (f"%{q}%", bas)): I.add(i); Z.append((t, f"SİNYAL   İddaa Sinyal · {g1}-{g2} · {dk:.0f}'"))
for i in I:
    e = None
    for t, a, b in al("ucuz_bot.db", "SELECT t, g1, g2 FROM skor WHERE iid=? ORDER BY t", (i,)):
        if (a, b) != e: Z.append((t, f"SKOR     {a}-{b}"))
        e = (a, b)
for t, g1, g2, of, a, b, d in al("bekle_vk.db", "SELECT o.t, s.g1, s.g2, o.ofs, o.u05, o.u15, o.durum FROM o JOIN s ON s.key=o.key WHERE s.mac LIKE ? AND o.src='akis' AND o.t>?", (f"%{q}%", bas)):
    Z.append((t, f"VOLKANO  (kaydedici +{of//60} dk) Üst {g1+g2+.5}: {a or '-'} · Üst {g1+g2+1.5}: {b or '-'} · {d}"))
for t, cz, sk, od in al("vk_kafes.db", "SELECT t, cz, skor, oran FROM iz WHERE mac LIKE ? AND t>?", (f"%{q}%", bas)): Z.append((t, f"VOLKANO  (kafes) {sk} Üst {cz}: {od}"))
J = subprocess.run(["journalctl", "-u", "vk-canli", "--since", "-24 hours", "--no-pager", "-o", "short-unix"], capture_output=True, text=True).stdout.splitlines(); s = None; n = 0; L = []
for x in J:
    if q.lower() in x.lower():
        try: t = float(x.split()[0])
        except ValueError: continue
        L.append((t, "BOT      " + x.split(": ", 1)[-1][15:240]))
Z += L if len(L) <= 60 else L[:30] + L[-30:]
print(f"{q}: {len(I)} maç, botun günlüğünde {len(L)} satır")
for t, x in sorted(Z, key=lambda z: z[0]): print(sa(t), x)
print("\n-- botun bekleme kodu"); S = open("/root/Volkano-Sinyal/vk_canli.py", encoding="utf-8").read().splitlines()
for i, x in enumerate(S):
    if any(k in x for k in ("SABIR_SN", "_akis_bekle(k", "alt sınır")): print(i + 1, x.strip()[:170])
