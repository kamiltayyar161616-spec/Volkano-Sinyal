"""Uzlaşı basket teşhis — SADECE OKUR: eşleşen canlı maçlarda iddaa pazarları + NowGoal ham MS satırları"""
import time, sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import uzlasi_basket as UB, ng_basket as NG
for _ in range(10):
    UB.ng_takip(); time.sleep(5)
S = UB._sess()
E = [e for e in S.get(UB.EVENTS, timeout=15).json()["data"]["events"] if e.get("il")]
n = 0
for e in E:
    mid = UB.esle(e["i"], e.get("hn") or "", e.get("an") or "")
    if not mid:
        continue
    d = S.get(UB.DETAY.format(e["i"]), timeout=10).json().get("data") or {}
    sc = d.get("sc") or {}
    print(f"\n### iddaa {e.get('hn')} - {e.get('an')}  skor {(sc.get('ht') or {}).get('c')}-{(sc.get('at') or {}).get('c')}  ->  NowGoal {mid} {UB.NGM.get(mid)}")
    for m in (d.get("m") or [])[:40]:
        print(f"  st {m.get('st')} sov {m.get('sov')} s {m.get('s')} :", [(x.get('n'), x.get('odd')) for x in (m.get('o') or [])][:4])
    t = NG._get(NG.APK + f"lq1x2.aspx?id={mid}&lang=4&ran={int(time.time()*1000)}", post=True).decode("utf-8", "replace")
    print("  NowGoal lq1x2 ham:", t[:700])
    n += 1
    if n >= 2:
        break
print("\neşleşen maç:", n, "· NowGoal canlı", len(UB.NGM))
