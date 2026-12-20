"""Volkano basket pazar numaraları — SADECE OKUR: canlı 2 basket maçının bütün pazarları (id, ad, çizgi örnekleri, seçenek adları/id'leri)"""
import sys; sys.path.insert(0, "/root/Volkano-Sinyal"); import iyms_kars as IK
v, _ = IK._vk_fx()
F = (v.get("Offer/GetFixtures", [("sportId", 3), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
print("Volkano canlı basket", len(F))
for f in F[:2]:
    d = v.get("Offer/GetEventMarkets", [("eventIds", f.get("ai")), ("dpId", v.DP_ID)])
    e = d[0] if isinstance(d, list) and d else (d or {})
    print("\n==", f.get("p"), "· ai", f.get("ai"), "· lei", e.get("lei"), "· sd", e.get("sd"))
    for pz in e.get("m", []) or []:
        B = pz.get("b") or []
        cz = sorted({b.get("bl") for b in B if b.get("bl") not in (None, "")}, key=lambda x: float(str(x).split(":")[0]) if str(x).replace(".", "").replace("-", "").isdigit() else 0)[:6]
        print(f"  id {pz.get('id'):>5} | {str(pz.get('n'))[:32]:<32} | seçenek {sorted({(b.get('id'), b.get('n')) for b in B})[:4]} | çizgi {cz} | bc {'var' if any(b.get('bc') for b in B) else 'YOK'}")
