"""06.12: 1xBet basketbol (sport=3) bülten ve maç detayı yapısını gösterir — SADECE OKUR, hiçbir yere yazmaz.
  python3 bk_xbet_probe.py"""
import json
from collections import defaultdict
import xbet as X

C = X._get(f"{X.B}/GetChampsZip?sport=3&lng=en&country=1").get("Value") or []
C = [c for c in C if c.get("GC") and not any(k in (c.get("L") or "") for k in ("Special", "Statistics", "Alternative", "Fantasy", "Cyber", "eSports", "3x3", "NBA 2K"))]
print(f"basketbol lig sayısı {len(C)} · toplam maç {sum(c.get('GC') or 0 for c in C)}")
print("örnek ligler:", [c.get("L") for c in C[:25]])
E = []
for c in C[:6]:
    V = X._get(f"{X.B}/Get1x2_VZip?sports=3&champs={c['LI']}&count=50&lng=en&mode=4&country=1&getEmpty=true").get("Value") or []
    E += [g for g in V if g.get("O1") and g.get("O2")]
print("bülten maç örneği:", json.dumps({k: E[0].get(k) for k in ("I", "O1", "O2", "S", "L")}, ensure_ascii=False) if E else "YOK")
for g in E[:2]:
    G = X._get(f"{X.B}/GetGameZip?id={g['I']}&lng=en&isSubGames=true&GroupEvents=true&countevents=500&grMode=4&partner=1&topGroups=&marketType=1").get("Value") or {}
    print(f"\n== {g['O1']} - {g['O2']} ({g.get('L')})  alt oyunlar (periyot):", [(s.get("I"), s.get("PN"), s.get("TG")) for s in (G.get("SG") or [])][:10])
    D = defaultdict(list)
    for ge in G.get("GE") or []:
        for a in ge.get("E") or []:
            for o in a:
                D[ge.get("G")].append((o.get("T"), o.get("P"), o.get("C")))
    for k in sorted(D):
        print(f"  G{k}: {len(D[k])} seçenek · ilk 8: {D[k][:8]}")
