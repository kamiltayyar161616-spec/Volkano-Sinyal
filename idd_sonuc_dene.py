"""İddaa Sinyal — sonuçlanmayan sinyal/kuponlar için Volkano sonuç servisini DENE. SADECE OKUR, hiçbir yere yazmaz.
iddaa olay detayı -> Betradar no (bri) -> sportfeedresultsapi.xtreme.bet sr:match:{bri} -> periyotlar."""
import sqlite3, sys, time
sys.path.insert(0, "/root/Volkano-Sinyal")
import requests
import ucuz_bot as U
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/iddaa_sinyal.db?mode=ro", uri=True)
n = time.time()
R = c.execute("SELECT key, iid, mac, t, g1, g2, h FROM s WHERE (h IS NULL AND t < ?) OR key IN (SELECT key FROM kupon WHERE durum='açık' AND t < ?) ORDER BY t DESC",
              (n - 10800, n - 10800)).fetchall()
print(f"denenecek {len(R)} sinyal")
for key, iid, mac, t, g1, g2, h in R:
    k = c.execute("SELECT durum, cz FROM kupon WHERE key=?", (key,)).fetchone()
    bri = None
    try:
        d = U.SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{iid}", timeout=10).json().get("data") or {}
        bri = d.get("bri")
    except Exception as ex:
        d = {"hata": str(ex)[:60]}
    P = None
    if bri:
        try:
            P = (requests.get(f"https://sportfeedresultsapi.xtreme.bet/api/public/Results/Sport/sr:match:{bri}", timeout=10).json() or {}).get("periods")
        except Exception as ex:
            P = f"hata {ex}"[:80]
    print(f"\n{time.strftime('%d.%m %H:%M', time.gmtime(t + 10800))} {mac[:40]} | sinyal skoru {g1}-{g2} | s.h={h} | kupon {k}")
    print(f"  iddaa iid {iid} · bri {bri} · iddaa detay {'var' if d and 'hata' not in d else d}")
    print(f"  Volkano periyotlar: {[(p.get('type'), p.get('typeName'), p.get('homeScore'), p.get('awayScore')) for p in P] if isinstance(P, list) else P}")
