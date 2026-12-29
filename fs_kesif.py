"""Flashscore oran karşılaştırması keşfi (SADECE OKUR). python3 fs_kesif.py <eventId>
Hangi ülke (geo) için kaç büro, hangi pazarlar (HOME_AWAY, OVER_UNDER...), örnek oranlar."""
import json, sys, urllib.request
ID = sys.argv[1]
U = "https://global.ds.lsapp.eu/odds/pq_graphql?_hash=oce&eventId={}&projectId=2&geoIpCode={}&geoIpSubdivisionCode={}"
H = {"User-Agent": "Mozilla/5.0", "x-fsign": "SW9D1eZo"}
hepsi = {}
for geo, sub in (("TR", "TR34"), ("DE", "DEBE"), ("GB", "GBENG"), ("US", "USNY"), ("PL", "PL14"), ("CZ", "CZ10"), ("RO", "ROB"), ("BR", "BRSP"), ("AU", "AUNSW")):
    try:
        with urllib.request.urlopen(urllib.request.Request(U.format(ID, geo, sub), headers=H), timeout=15) as f:
            d = json.loads(f.read().decode())["data"]["findOddsByEventId"]
    except Exception as e:
        print(geo, "hata", repr(e)[:80]); continue
    B = {b["bookmaker"]["id"]: b["bookmaker"]["name"] for b in (d.get("settings") or {}).get("bookmakers") or []}
    hepsi.update(B)
    O = d.get("odds") or []
    pz = {}
    for o in O:
        k = f"{o.get('bettingType')}/{o.get('bettingScope')}"
        pz.setdefault(k, set()).add(o.get("bookmakerId"))
    print(f"{geo}: büro {len(B)} · pazar " + ", ".join(f"{k} ({len(v)} büro)" for k, v in sorted(pz.items())))
    if geo == "TR":
        print("  anahtarlar:", list(d.keys()))
        if O:
            print("  örnek oran:", json.dumps(O[0], ensure_ascii=False)[:600])
print(f"\nTÜM ülkelerde farklı büro: {len(hepsi)}")
print(", ".join(sorted(hepsi.values())))
