"""06.12 kullanıcı: BetOracle maçlarına gerçek 1X2 oranı eşleştirmek için NowGoal (ng_match) + 1xBet (xbet.db) maç öncesi oranlarını
tarih aralığında JSON'a döker. SADECE OKUR (hiçbir tabloya yazmaz). Çıktı: static/ng_oran.json (SAHA'dan indirilebilir).
  python3 ng_oran_dok.py 2026-12-03 2026-12-07"""
import json, os, sqlite3, sys

KOK = os.path.dirname(os.path.abspath(__file__))
bas, son = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ("2026-12-03", "2026-12-07")


def ro(yol):
    return sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=30)


ng = ro(os.path.join(KOK, "data", "nowgoal.db"))
ng.row_factory = sqlite3.Row
R = ng.execute("""SELECT mid, home, away, league_ng, kickoff_utc, status, market_json, volkano_json, ft_h, ft_a
                  FROM ng_match WHERE kickoff_utc >= ? AND kickoff_utc < ?""", (bas, son)).fetchall()
X = {}
xp = os.path.join(KOK, "data", "xbet", "xbet.db")
if os.path.exists(xp):
    x = ro(xp)
    for mid, at, ms in x.execute("SELECT s.mid, s.at, s.ms FROM s JOIN e ON e.mid = s.mid WHERE e.ko >= ? AND e.ko < ? AND s.ms IS NOT NULL ORDER BY s.at",
                                 (bas, son)):
        X[mid] = ms                       # en son (maç öncesi) 1xBet 1X2
out = []
for r in R:
    def js(k):
        try:
            return json.loads(r[k]) if r[k] else None
        except Exception:
            return None
    mk, vk = js("market_json"), js("volkano_json")
    out.append({"mid": r["mid"], "ev": r["home"], "dep": r["away"], "lig": r["league_ng"], "ko": r["kickoff_utc"], "durum": r["status"],
                "ft": [r["ft_h"], r["ft_a"]], "piyasa_p": (mk or {}).get("p"), "piyasa_kaynak": (mk or {}).get("sources"),
                "piyasa_odds": (mk or {}).get("odds"), "vk": (vk or {}).get("odds"), "x1x2": X.get(r["mid"])})
os.makedirs(os.path.join(KOK, "static"), exist_ok=True)
yol = os.path.join(KOK, "static", "ng_oran.json")
json.dump(out, open(yol, "w"), ensure_ascii=False)
print(f"{len(out)} maç · piyasa ihtimali {sum(1 for o in out if o['piyasa_p'])} · Volkano oranı {sum(1 for o in out if o['vk'])}"
      f" · 1xBet oranı {sum(1 for o in out if o['x1x2'])} · {os.path.getsize(yol) // 1024} KB -> {yol}")
