"""20.12: keşif 3 — SADECE OKUR. (a) iddaa canlı basket skorunun nerede olduğu (olay listesi / detay anahtarları), (b) Volkano basket (sportId 3) maç adları nereden gelir."""
import json, sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import ucuz_bot as U, iyms_kars as IK
E = U.SI.get("https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true", timeout=15).json().get("data", {}).get("events", [])
print("iddaa basket canlı liste:", len(E))
for e in E[:3]:
    print(" OLAY:", json.dumps(e, ensure_ascii=False)[:600])
if E:
    d = U.SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{E[0]['i']}", timeout=10).json()
    dd = d.get("data") or {}
    print(" DETAY üst anahtarlar:", list(d.keys()), "| data anahtarları:", list(dd.keys()))
    print(" DETAY (m hariç):", json.dumps({k: v for k, v in dd.items() if k != "m"}, ensure_ascii=False)[:700])
v, fx = IK._vk_fx()
print("\nVolkano fikstür örneği:", json.dumps((fx or [{}])[0], ensure_ascii=False)[:400])
print("fikstürde spor dağılımı:", {k: sum(1 for f in fx if (f.get('spor_id') or f.get('si')) == k) for k in set((f.get('spor_id') or f.get('si')) for f in fx)})
for yol, prm in (("Offer/GetFixtures", [("sportId", 3), ("phaseFilter", "L"), ("dpId", v.DP_ID)]),
                 ("Offer/GetEvents", [("sportId", 3), ("phaseFilter", "L"), ("dpId", v.DP_ID)])):
    try:
        r = v.get(yol, prm)
        L = r if isinstance(r, list) else (r or {}).get("e") or (r or {}).get("events") or r
        print(f"\n{yol}:", type(r).__name__, (len(L) if hasattr(L, '__len__') else ''), json.dumps(L[0] if isinstance(L, list) and L else L, ensure_ascii=False)[:500])
    except Exception as ex:
        print(f"\n{yol}: HATA", repr(ex)[:150])
