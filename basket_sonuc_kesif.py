"""iddaa maç sonu skor kaynağı keşfi (sadece okur): biten bir basket maçı için aday adresleri dener"""
import sqlite3, time, json, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, "/root/Volkano-Sinyal"); import ucuz_bot as U
c = sqlite3.connect("/root/Volkano-Sinyal/data/basket.db")
iid, mac, se, sd = c.execute("SELECT iid, mac, se, sd FROM olay WHERE bitti=1 ORDER BY son_t DESC LIMIT 1").fetchone()
r = c.execute("SELECT sc FROM olay WHERE iid=?", (iid,)).fetchone()
print("örnek biten maç:", iid, mac, "son görülen", se, sd)
bugun = datetime.now(timezone(timedelta(hours=3))).strftime("%Y-%m-%d")
B = "https://sportsbookv2.iddaa.com"
A = [f"{B}/sportsbook/event/{iid}", f"{B}/sportsbook/results?st=2", f"{B}/sportsbook/result?st=2", f"{B}/sportsbook/results?st=2&date={bugun}",
     f"{B}/sportsbook/event-results?st=2&date={bugun}", f"{B}/sportsbook/eventresults?st=2", f"{B}/sportsbook/results/{iid}", f"{B}/sportsbook/result/{iid}",
     f"{B}/sportsbook/event-result/{iid}", f"{B}/sportsbook/events?st=2&type=0&version=0&live=false", f"{B}/sportsbook/events?st=2&type=1&version=0",
     f"{B}/sportsbook/results?sportId=2&date={bugun}", f"{B}/sportsbook/scores?st=2", f"{B}/sportsbook/livescore?st=2",
     f"https://statisticsv2.iddaa.com/statistics/eventsummary/2/{iid}", f"https://sportsbookv2.iddaa.com/sportsbook/event/{iid}/result"]
for u in A:
    try:
        x = U.SI.get(u, timeout=10); t = x.text
        print(f"{x.status_code} {len(t):>7} {'İÇERİYOR' if str(iid) in t else '        '} {u}\n      {t[:160]!r}")
    except Exception as ex:
        print("ERR", u, repr(ex)[:80])
