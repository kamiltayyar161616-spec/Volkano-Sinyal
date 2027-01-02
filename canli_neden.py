"""02.01: bugünkü her canlı sinyalde ne oldu? iddaa skoru sinyalden kaç sn sonra değişti (gol zaten atılmış mıydı), Volkano'da oran neydi. SADECE OKUR."""
import json, re, sqlite3, subprocess, time
from bisect import bisect_right
from collections import defaultdict
D = "/root/Volkano-Sinyal/data/"; ro = lambda p: sqlite3.connect(f"file:{D}{p}?mode=ro", uri=True, timeout=30); sa = lambda t: time.strftime("%d.%m %H:%M:%S", time.gmtime(t + 10800))
b0 = time.time() - 4 * 86400; u = ro("ucuz_bot.db"); SK = defaultdict(list); M = defaultdict(list)
for i, t, g1, g2 in u.execute("SELECT iid,t,g1,g2 FROM skor WHERE t>? ORDER BY iid,t", (b0 - 9000,)): SK[i].append((t, g1 + g2))
kol = [x[1] for x in u.execute("PRAGMA table_info(iz)")]; mk = "mac" if "mac" in kol else "iid"
for t, i, dk, g1, g2, m, d, r in u.execute(f"SELECT t,iid,dk,g1,g2,{mk},idd_dus,r FROM iz WHERE sinyal LIKE 'Üst%' AND t>?", (b0,)): M[(i, g1, g2)].append((t, dk or 0, str(m), d or 0, 9 if r is None else r))
S = []
for (i, g1, g2), X in M.items():
    X.sort(); t0, dk, m = X[0][:3]; X = [x for x in X if x[0] - t0 <= 40]
    if len(X) >= 2: S.append((t0, i, dk, m, g1, g2, "ucuz güç " + ("3+" if len(X) >= 3 else "2")))
s = ro("iddaa_sinyal.db"); kol = [x[1] for x in s.execute("PRAGMA table_info(s)")]; mk = "mac" if "mac" in kol else "ev||' - '||dep"; tk = "t" if "t" in kol else "st"
for t, i, dk, m, g1, g2 in s.execute(f"SELECT {tk},iid,dk,{mk},g1,g2 FROM s WHERE tip='ana' AND {tk}>?", (b0,)): S.append((t, i, dk or 0, str(m), g1, g2, "iddaa sinyal"))
B = {}
for x in open("/root/volkano-bot/iddaa_oynanan.jsonl"):
    try: j = json.loads(x); B[(j.get("iid"), j.get("skor"))] = j
    except ValueError: pass
S.sort(); gun = time.strftime("%d.%m", time.gmtime(time.time() + 10800)); O = defaultdict(list); print("BUGÜNKÜ SİNYALLER (gol = iddaa skorunda sonraki golün sinyalden kaç sn sonra göründüğü)")
for t, i, dk, m, g1, g2, k in S:
    L = SK.get(i, []); z = next((a - t for a, g in L[bisect_right([q[0] for q in L], t):] if g > g1 + g2), None); O[k].append(z); O["HEPSİ"].append(z)
    if sa(t)[:5] == gun: j = B.get((i, f"{g1}-{g2}")) or {}; print(f"  {sa(t)[6:]} {k:13} {m[:38]:38} {g1}-{g2} {dk:.0f}' · gol {'%d sn' % z if z is not None else 'yok/bekliyor'} · {j.get('durum', 'kayıt yok')} {str(j.get('neden') or j.get('o') or '')[:95]}")
print("\nSON 4 GÜN: sinyalden sonra gol ne kadar çabuk göründü")
for k, Z in O.items(): n = len(Z); f = lambda a, b: f"%{100 * sum(z is not None and a <= z < b for z in Z) / n:.0f}"; print(f"  {k:14}{n:4} sinyal · ilk 60 sn {f(0, 60)} · 60-120 sn {f(60, 120)} · 2-5 dk {f(120, 300)} · 5 dk+ {f(300, 1e9)} · gol yok {100 * sum(z is None for z in Z) / n:.0f}%")
print("\nKOMBİ SON:"); print(subprocess.run("journalctl -u kombi-bot -n 6 --no-pager -o cat | cut -c1-420", shell=True, capture_output=True, text=True).stdout)
print("KOMBİ RET SEBEBİ:")
try:
    import sys; sys.path[:0] = ["/root", "/root/Volkano-Sinyal"]; import kombi_bot as B, vk_bot as V
    at, _ = V.token(); gizli = lambda o: {k: gizli(v) for k, v in o.items() if not re.search("user|player|name$|email|token|ip", k, re.I) or k in ("marketName",)} if isinstance(o, dict) else [gizli(v) for v in o] if isinstance(o, list) else o
    for x in [x for x in B.son_hal().values() if x["durum"] == "ret" and x.get("ticket")][-2:]:
        _, z = V._http(V.env("sport.api.integration") + "api/public/Ticket/GetMyTicketDetails", {"ticketId": x["ticket"]}, tok=at, params={"t": V.env("tenant.id")}); print(" ", x["no"], x["oran"], x.get("durumlar"), json.dumps(gizli(z), ensure_ascii=False)[:2600])
except Exception as e: print("  okunamadı", repr(e)[:200])
