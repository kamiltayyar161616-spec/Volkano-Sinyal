"""Volkano basket pazar numaraları + snapshot/taze oran karşılaştırması — SADECE OKUR"""
import sys, json, sqlite3; sys.path.insert(0, "/root/Volkano-Sinyal"); import iyms_kars as IK
v, _ = IK._vk_fx()
F = (v.get("Offer/GetFixtures", [("sportId", 3), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
print("Volkano canlı (sportId 3)", len(F), "· spor alanları:", sorted({str(f.get("si") or f.get("s") or "?") for f in F})[:8])
n = 0
for f in F:
    if not any(str(x.get("pn")).lower() == "betradar" for x in f.get("v") or []):
        continue
    d = v.get("Offer/GetEventMarkets", [("eventIds", f.get("ai")), ("dpId", v.DP_ID)])
    e = d[0] if isinstance(d, list) and d else (d or {})
    M = e.get("m", []) or []
    if not any(str(pz.get("id")) == "225" for pz in M):
        continue
    n += 1
    print("\n==", [x.get("n") for x in f.get("p") or [] if isinstance(x, dict)], "· lei", e.get("lei"), f.get("lei"))
    for pz in M:
        B = pz.get("b") or []
        cz = [b.get("bl") for b in B][:8]
        print(f"  id {str(pz.get('id')):>5} | {str(pz.get('n'))[:28]:<28} | {sorted({(b.get('id'), b.get('n')) for b in B})[:3]} | çizgi {cz}")
    if n >= 2:
        break
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True)
print("\n== bahis anı TAZE oran vs sinyal anı SNAPSHOT oran (aynı barem) ==")
for t, iid, mac, L, taraf, od, neden in c.execute("SELECT t, iid, mac, cizgi, taraf, oran, neden FROM bahis ORDER BY t DESC LIMIT 15"):
    r = c.execute("SELECT vk, cizgi, dk FROM sinyal WHERE iid=? AND tip='ucuz' AND t<=? ORDER BY t DESC LIMIT 1", (iid, t + 5)).fetchone()
    vk = json.loads(r[0] or "{}") if r else {}
    print(f"  {mac[:30]:<30} {taraf} {L} · taze {od} · snapshot {vk.get('+0')} · {neden[:40] if neden else ''}")
