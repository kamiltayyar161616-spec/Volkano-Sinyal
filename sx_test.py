"""SX Bet'in kendi verisine bu sunucudan ulaşılıyor mu, anahtar istiyor mu, NowGoal'daki SX oranı ne kadar taze? SADECE OKUR, kayıt yok."""
import calendar, json, os, re, sqlite3, time, urllib.error, urllib.request
A = "https://api.sx.bet"; now = time.time(); H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def al(u, h=H):
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=20) as r: return r.status, r.read().decode("utf-8", "replace"), time.time() - t
    except urllib.error.HTTPError as e: return e.code, e.read().decode("utf-8", "replace")[:200], time.time() - t
    except Exception as e: return 0, str(e)[:150], time.time() - t


print("1) SX BET'İN KENDİSİ"); M, key = [], ""
for s in range(20):
    k, b, sn = al(f"{A}/markets/active?sportIds=5&type=1&pageSize=50" + (f"&paginationKey={key}" if key else ""))
    if s == 0: print(f"  maç listesi: cevap {k}, {sn:.1f} sn" + ("" if k == 200 else " · " + b[:150]))
    if k != 200: break
    d = json.loads(b).get("data") or {}; M += d.get("markets") or []; key = d.get("nextKey")
    if not key or not d.get("markets"): break
    time.sleep(.2)
Y = [m for m in M if now < (m.get("gameTime") or 0) < now + 86400]; print(f"  maç sonucu pazarı {len(M)}, önümüzdeki 24 saatte {len({(m.get('teamOneName'), m.get('gameTime')) for m in Y})} maç")
if M:
    m = (Y or M)[0]; print("  örnek:", json.dumps({x: m.get(x) for x in ("teamOneName", "teamTwoName", "outcomeOneName", "outcomeTwoName", "type", "gameTime", "leagueLabel", "sportXeventId")}, ensure_ascii=False)); hs = ",".join(x["marketHash"] for x in (Y or M)[:3]); tek = m["marketHash"]; USDC = "0x6629Ce1Cf35Cc1329ebB4F63202F3f197b3F050B"
    for ad, u in (("en iyi oran (eski)", f"{A}/orders/odds/best?marketHashes={hs}&baseToken={USDC}"), ("en iyi oran (yeni)", f"{A}/orders-v3/odds/best?marketHashes={hs}"), ("emir defteri", f"{A}/orderbook-v3/snapshot/market?marketHash={tek}&showTakerPerspective=true"), ("emirler (eski)", f"{A}/orders?marketHashes={tek}"), ("son bahisler", f"{A}/trades?marketHashes={tek}&pageSize=3")):
        k, b, sn = al(u); print(f"  {ad}: cevap {k}, {sn:.1f} sn · {b[:260]}"); time.sleep(.4)
print("\n2) NOWGOAL'DAKİ SX ORANI NE KADAR TAZE (3 saat içinde başlayacak maçlar)")
iso = lambda t: time.strftime("%Y-%m-%dT%H:%M", time.gmtime(t)); c = sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True, timeout=60); R = c.execute("SELECT mid, home, away FROM ng_match WHERE kickoff_utc BETWEEN ? AND ? AND home<>'' ORDER BY kickoff_utc LIMIT 60", (iso(now), iso(now + 10800))).fetchall(); c.close(); D = {"SX Bet": [], "Pinnacle": [], "1xBet": []}
for mid, h, a in R:
    k, b, _ = al(f"https://1x2.goaloo908.com/{mid}.js", {"User-Agent": "Mozilla/5.0", "Referer": "https://www.nowgoal.net/"}); time.sleep(.4)
    g = re.search(r"var game=Array\((.*?)\);", b, re.S)
    for row in re.findall(r'"([^"]*)"', g.group(1)) if g else []:
        f = row.split("|")
        if len(f) > 20 and f[2] in D:
            try: z = f[20].split(","); D[f[2]].append((time.time() - calendar.timegm((int(z[0]), int(z[1].split("-")[0]), int(z[2]), int(z[3]), int(z[4]), int(z[5]) if len(z) > 5 else 0))) / 60)
            except (ValueError, IndexError): pass
print(f"  bakılan {len(R)} maç")
for s, v in D.items():
    v.sort(); print(f"  {s}: {len(v)} maçta var" + (f" · son oran değişimi en taze {v[0]:.0f} dk, ortanca {v[len(v) // 2]:.0f} dk önce" if v else ""))
