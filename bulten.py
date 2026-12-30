"""iddaa bülteni: şu andan verilen saate kadar başlayacak maçlar — SADECE OKUR. python3 bulten.py 23:30"""
import json, sys, time, urllib.request
s = sys.argv[1] if len(sys.argv) > 1 else "23:59"; now = time.time(); g = (now + 10800) // 86400 * 86400 - 10800; bit = g + int(s[:2]) * 3600 + int(s[3:]) * 60
if bit < now: bit += 86400
f = lambda v: f"{v:.2f}" if v else "-"
for ad, st in (("FUTBOL", 1), ("BASKETBOL", 2)):
    r = urllib.request.Request(f"https://sportsbookv2.iddaa.com/sportsbook/events?st={st}&type=0&version=0", headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    L = []
    for e in json.loads(urllib.request.urlopen(r, timeout=30).read())["data"]["events"]:
        k = float(e.get("d") or 0); k = k / 1000 if k > 1e12 else k
        if e.get("sid") != st or not now < k <= bit: continue
        O = {(m.get("st"), str(m.get("sov"))): {str(o.get("n")).lower(): o.get("odd") for o in m.get("o", [])} for m in e.get("m", [])}
        ms = next((v for (t, _), v in O.items() if t == (1 if st == 1 else 2)), {}); q = lambda c, n: f((O.get((101, c)) or {}).get(n))
        L.append((k, f"{e.get('hn')} - {e.get('an')}", " / ".join(f(ms.get(x)) for x in ("102" if st == 1 else "12")) + (f" | 1.5 A {q('1.5','alt')} Ü {q('1.5','üst')} | 2.5 A {q('2.5','alt')} Ü {q('2.5','üst')}" if st == 1 else "")))
    print(f"\n== {ad}: {s}'a kadar {len(L)} maç")
    if st == 1 or "basket" in sys.argv:
        for k, m, o in sorted(L): print(time.strftime("%H:%M", time.gmtime(k + 10800)), m, "|", o)
