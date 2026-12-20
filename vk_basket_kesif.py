"""20.12: Volkano basket keşfi — SADECE OKUR. Volkano canlı snapshot'ta basket hangi sportId, maç bilgisi ve Alt/Üst pazar yapısı."""
import json, sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import iyms_kars as IK
v, fx = IK._vk_fx()
print("DP_ID:", v.DP_ID)
for sid in (1, 2, 3, 4):
    try:
        L = v.get("Offer/GetSnapshotEventMarkets", [("sportId", sid), ("phaseFilter", "L"), ("dpId", v.DP_ID)])
    except Exception as ex:
        print("sportId", sid, "HATA", repr(ex)[:120]); continue
    L = L if isinstance(L, list) else []
    print(f"\nsportId {sid}: {len(L)} canlı olay")
    if not L:
        continue
    x = L[0]
    print(" anahtarlar:", list(x.keys()))
    print(" e:", json.dumps(x.get("e"), ensure_ascii=False)[:500])
    M = x.get("m") or []
    print(" pazar sayısı:", len(M))
    for m in M[:25]:
        b = m.get("b") or []
        print("  m.id", m.get("id"), "|", {k: m[k] for k in m if k not in ("b",)} if len(str({k: m[k] for k in m if k != 'b'})) < 160 else str({k: m[k] for k in m if k != 'b'})[:160],
              "| bets:", [(y.get("id"), y.get("bl"), y.get("od")) for y in b][:6])
    if sid != 1:
        for y in L[1:4]:
            print(" diğer:", json.dumps(y.get("e"), ensure_ascii=False)[:250])
