"""SX Bet ve Smarkets oranı siteden anahtarsız, doğrudan okunuyor mu? SADECE OKUR."""
import json, os, time, urllib.error, urllib.parse, urllib.request
SX = os.environ.get("T_SX", "https://api.sx.bet"); SM = os.environ.get("T_SM", "https://api.smarkets.com/v3"); USDC = "0x6629Ce1Cf35Cc1329ebB4F63202F3f197b3F050B"; now = time.time()


def al(u):
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}), timeout=20) as r: k, b = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e: k, b = e.code, e.read().decode("utf-8", "replace")
    except Exception as e: k, b = 0, str(e)
    try: d = json.loads(b)
    except ValueError: d = {}
    time.sleep(.3); return k, d if isinstance(d, dict) else {}, b, time.time() - t


def yaz(ad, k, b, sn, n=220): print(f"  {ad}: cevap {k}, {sn:.1f} sn" + ("" if k == 200 else " · " + b[:n].replace("\n", " ")))


print("1) SX BET"); k, d, b, sn = al(f"{SX}/markets/active?sportIds=5&type=1&pageSize=50"); yaz("maç listesi", k, b, sn)
M = [m for m in ((d.get("data") or {}).get("markets") or []) if isinstance(m, dict) and m.get("marketHash")]; print(f"  okunan pazar: {len(M)}")
if M:
    m = M[0]; print("  örnek:", m.get("teamOneName"), "-", m.get("teamTwoName"), "·", m.get("outcomeOneName"), "/", m.get("outcomeTwoName")); hs = ",".join(x["marketHash"] for x in M[:10])
    for ad, u in (("en iyi oran (eski)", f"{SX}/orders/odds/best?marketHashes={hs}&baseToken={USDC}"), ("en iyi oran (yeni)", f"{SX}/orders-v3/odds/best?marketHashes={hs}"), ("oynanan bahisler", f"{SX}/trades?marketHashes={hs}&pageSize=5")):
        k, d, b, sn = al(u); yaz(ad, k, b, sn)
        if k == 200: print("   ", b[:350].replace("\n", " "))
print("\n2) SMARKETS"); bas = urllib.parse.quote(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)))
k, d, b, sn = al(f"{SM}/events/?state=upcoming&type=football_match&start_datetime_min={bas}&sort=start_datetime,id&limit=50"); yaz("maç listesi", k, b, sn); E = d.get("events") or []; print(f"  okunan maç: {len(E)}")
if E:
    print("  örnek:", E[0].get("name"), E[0].get("start_datetime")); ids = ",".join(str(e["id"]) for e in E[:20])
    k, d, b, sn = al(f"{SM}/events/{ids}/markets/"); yaz("pazarlar", k, b, sn); P = d.get("markets") or []
    W = [p for p in P if "WINNER" in json.dumps(p.get("market_type") or "").upper() or "full-time result" in str(p.get("name")).lower()]; print(f"  pazar {len(P)}, maç sonucu {len(W)}")
    if W:
        ms = ",".join(str(p["id"]) for p in W[:20]); k, c, b, sn = al(f"{SM}/markets/{ms}/contracts/"); yaz("seçenekler", k, b, sn); k, q, b, sn = al(f"{SM}/markets/{ms}/quotes/"); yaz("oranlar", k, b, sn); AD = {str(e["id"]): e.get("name") for e in E}; tam = 0
        for p in W[:20]:
            o = []
            for x in c.get("contracts") or []:
                if str(x.get("market_id")) != str(p["id"]): continue
                f = [z["price"] for z in ((q.get(str(x["id"])) or {}).get("offers") or []) if z.get("price")]; o.append(f"{x.get('name')} {10000 / min(f):.2f}" if f else f"{x.get('name')} yok")
            if o and not any(z.endswith(" yok") for z in o):
                tam += 1
                if tam <= 5: print(f"   {AD.get(str(p.get('event_id')))}: " + " · ".join(o))
        print(f"  1/X/2 oranı tam okunan: {tam}/{len(W[:20])}")
print("\nBİTTİ (hiçbir şey değiştirilmedi)")
