"""Sportradar gismo keşfi (sadece okur): iddaa uygulaması widgets.fn.sportradar.com kullanıyor -> Betradar id ile maç bilgisi/sonucu"""
import sys, json; sys.path.insert(0, "/root/Volkano-Sinyal"); import ucuz_bot as U, requests
E = [e for e in U.SI.get("https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true", timeout=15).json()["data"]["events"] if e.get("il")]
b = E[0]["bri"]; print("canlı:", b, E[0]["hn"], "-", E[0]["an"])
H = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36", "Origin": "https://www.iddaa.com", "Referer": "https://www.iddaa.com/"}
for cl in ("common", "iddaa", "sportradar", "betradar"):
    for yol in ("match_info", "match_timelinedelta", "match_detailsextended"):
        u = f"https://widgets.fn.sportradar.com/{cl}/tr/Etc:UTC/gismo/{yol}/{b}"
        try:
            r = requests.get(u, headers=H, timeout=10); t = r.text
            print(f"{r.status_code} {len(t):>7} {u}")
            if r.status_code == 200 and '"match"' in t:
                d = r.json()["doc"][0]["data"]; m = d.get("match") or {}
                print("     ", json.dumps({k: m.get(k) for k in ("_id", "result", "periods", "status", "matchstatus", "p", "ended")}, ensure_ascii=False)[:400])
        except Exception as ex:
            print("ERR", u, repr(ex)[:80])
