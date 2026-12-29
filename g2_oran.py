"""29.12 kullanıcı: strateji +1.5 Üst (sinyal skoru + 2 gol). SADECE OKUR.
Botun gördüğü bütün sinyaller (oynanan.jsonl: oynanan + ret + atla) -> sonuç (iddaa_skor.sonuc) ile grup × dakika bandında:
 sinyalden sonra +1 gol oranı, +2 gol oranı, ve +1.5 Üst için %12 vergiden sonra %10 kâr bırakan EN DÜŞÜK oran = 1 + (1.10/p − 1)/0.88."""
import json, sys
from collections import defaultdict
sys.path.insert(0, "/root/Volkano-Sinyal")
import iddaa_skor
L = [json.loads(x) for x in open("/root/volkano-bot/oynanan.jsonl") if x.strip()]
print("kayıt", len(L), "· alanlar:", list(L[0].keys())[:30] if L else None)
G, gor, sc = defaultdict(list), set(), {}
for r in L:
    k = r.get("key") or f"{r.get('iid')}|{r.get('t')}"
    if k in gor or r.get("iid") is None or r.get("g1") is None:
        continue
    gor.add(k)
    iid = r["iid"]
    if iid not in sc:
        try:
            sc[iid] = iddaa_skor.sonuc(iid)
        except Exception:
            sc[iid] = None
    s = sc[iid]
    if not (s and s[0] is not None):
        continue
    dk = r.get("dk") or 0
    kay = str(r.get("kaynak") or "?")
    grp = "iddaa sinyal" if "iddaa" in kay else ("ucuz güç 3+" if any(f"güç {n}" in kay for n in range(3, 9)) else ("ucuz güç 2 " + ("düşüş var" if "var" in kay else "düşüş yok")) if "güç 2" in kay else kay[:24])
    bant = "0-30" if dk < 31 else "31-45" if dk < 46 else "46-60" if dk < 61 else "61-75" if dk < 76 else "76+"
    fark = s[0] + s[1] - (r["g1"] + r["g2"])
    G[(grp, bant)].append(fark)
print(f"sonuçlu sinyal {sum(len(v) for v in G.values())}\n")
print(f"{'grup':24} {'dk':6} {'n':>4} {'+1 gol':>7} {'+2 gol':>7}  +1.5 Üst alt oran (%10 kâr, vergili)")
for (g, b), F in sorted(G.items()):
    p1 = sum(f >= 1 for f in F) / len(F); p2 = sum(f >= 2 for f in F) / len(F)
    alt = 1 + (1.10 / p2 - 1) / 0.88 if p2 else None
    print(f"{g:24} {b:6} {len(F):4} {100*p1:6.0f}% {100*p2:6.0f}%  {alt:.2f}" if alt else f"{g:24} {b:6} {len(F):4} {100*p1:6.0f}% {100*p2:6.0f}%  -")
