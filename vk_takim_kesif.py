"""29.12 Volkano canlı TAKIM TOPLAM GOL pazarı keşfi — SADECE OKUR. python3 vk_takim_kesif.py
iddaa canlı futbolundan ilk birkaç maçı Betradar yoluyla (vk_canli._vk_betradar) çeker, tüm pazar numaralarını ve çizgilerini yazar."""
import sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import vk_canli as K, ucuz_bot as U
E = U.SI.get("https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=0&version=0&live=true", timeout=20).json()["data"]["events"]
n = 0
for e in E:
    sc = e.get("sc") or {}
    try:
        g1, g2 = int((sc.get("ht") or {}).get("c") or 0), int((sc.get("at") or {}).get("c") or 0)
    except (TypeError, ValueError):
        continue
    mac = f"{e.get('hn')} - {e.get('an')}"
    try:
        pz, _, _ = K._vk_betradar({"mac": mac, "iid": e["i"], "g1": g1, "g2": g2, "key": f"{e['i']}|kesif"})
    except Exception as ex:
        pz = None
    if not pz:
        continue
    print(f"\n== {mac} · skor {g1}-{g2} · pazar sayısı {len(pz)}")
    for mid in sorted(pz, key=lambda s: (len(s), s)):
        for bl, sec in list(pz[mid].items())[:2]:
            print(f"  {mid:>5} {bl!r:7} " + " ".join(f"{k}={v.get('od')}" for k, v in list(sec.items())[:3]))
    n += 1
    if n >= 2:
        break
print("\nbulunan maç", n)
