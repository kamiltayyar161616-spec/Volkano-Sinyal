"""statisticsv2.iddaa.com keşfi (sadece okur): canlı bir basket maçının iid ve bri'si ile istatistik/sonuç adresleri"""
import sys; sys.path.insert(0, "/root/Volkano-Sinyal"); import ucuz_bot as U
E = [e for e in U.SI.get("https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true", timeout=15).json()["data"]["events"] if e.get("il")]
e = E[0]; i, b = e["i"], e.get("bri"); print("canlı:", i, b, e["hn"], "-", e["an"])
S = "https://statisticsv2.iddaa.com/statistics"
A = []
for x in (i, b):
    A += [f"{S}/eventsummary/2/{x}", f"{S}/eventsummary/{x}", f"{S}/event/{x}", f"{S}/match/{x}", f"{S}/eventdetail/2/{x}", f"{S}/score/{x}",
          f"{S}/livescore/2/{x}", f"{S}/eventinfo/2/{x}", f"{S}/header/2/{x}", f"{S}/matchinfo/2/{x}"]
A += [f"{S}/livescore/2", f"{S}/results/2", f"{S}/fixture/2", f"{S}/sport/2/results"]
for u in A:
    try:
        r = U.SI.get(u, timeout=10); t = r.text
        if r.status_code == 200 and len(t) > 45: print(f"200 {len(t):>7} {u}\n      {t[:220]!r}")
        else: print(f"{r.status_code} {len(t):>7} {u}")
    except Exception as ex:
        print("ERR", u, repr(ex)[:60])
