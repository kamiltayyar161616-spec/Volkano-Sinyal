"""iddaa'da bugün oranı ilk kaydımıza göre çok düşen maçlar — SADECE OKUR. Kullanım: python3 idd_bugun.py [eşik=25]
İlk oran: data/iddaa_yuzde*.db ilk kayıt · şimdiki oran: iddaa bülteni (canlı istek; başlamış maçta son kaydımız)"""
import json, os, sqlite3, sys, time, urllib.request
K = os.environ.get("K", "/root/Volkano-Sinyal/data"); E = float(sys.argv[1]) if len(sys.argv) > 1 else 25
sa = lambda t: time.strftime("%d.%m %H:%M", time.gmtime(t + 10800)); now = time.time(); g0 = (now + 10800) // 86400 * 86400 - 10800
for spor, st, db in (("FUTBOL", 1, "iddaa_yuzde.db"), ("BASKETBOL", 2, "iddaa_yuzde_basket.db")):
    ADLAR = {1: "MS", 101: "Alt/Üst", 89: "KG"} if st == 1 else {2: "MS"}
    try:
        r = urllib.request.Request(f"https://sportsbookv2.iddaa.com/sportsbook/events?st={st}&type=0&version=0", headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        B = {e["i"]: e for e in json.loads(urllib.request.urlopen(r, timeout=30).read())["data"]["events"]}
    except Exception as e: B = {}; print("bülten alınamadı, son kayda bakıyorum:", str(e)[:80])
    c = sqlite3.connect(f"file:{K}/{db}?mode=ro", uri=True, timeout=30); L = []; n = 0; bugun = set()
    for iid, ev, dep, ko, t0 in c.execute("SELECT iid, ev, dep, ko, ilk_t FROM mac WHERE ko>=? AND ko<?", (g0, g0 + 86400 + 6 * 3600)).fetchall():
        S = c.execute("SELECT t, js FROM snap WHERE iid=? ORDER BY t", (iid,)).fetchall()
        if not S: continue
        n += 1; ilk, son = {}, {}
        for t, js in S:
            for s, sov, o in json.loads(js).values():
                if s in ADLAR:
                    for no, v in o.items():
                        if v[1] and v[1] > 1: ilk.setdefault((s, sov, no), (v[1], v[0])); son[s, sov, no] = v[1]
        e = B.get(iid)
        if e and ko > now:
            for m in e.get("m", []):
                if m.get("st") in ADLAR:
                    for o in m.get("o", []):
                        k = (m["st"], m.get("sov"), str(o.get("no")))
                        if k in ilk and (o.get("odd") or 0) > 1: son[k] = o["odd"]
        for k, (a, ad) in ilk.items():
            d = 100 * (1 - son[k] / a)
            if d >= E: L.append((k[0] not in (1, 2), ko, f"{ev} - {dep}", ADLAR[k[0]], k[1] or "", ad, a, son[k], d, t0))
    print(f"\n== {spor}: bugün (yarın 06:00'ya kadar) kaydımızda {n} maç · bültende toplam {len(B)} · ≥%{E:.0f} düşen {len({x[2] for x in L})} maç")
    for _, ko, mac, pz, sov, ad, a, b, d, t0 in sorted(L):
        print(f"{sa(ko)} {'(başladı)' if ko <= now else ''} {mac} | {pz} {sov} {ad}: {a:.2f} → {b:.2f} (-%{d:.0f}) · ilk kayıt {sa(t0)}")
