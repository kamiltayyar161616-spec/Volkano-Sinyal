"""20.12: keşif 4 — SADECE OKUR. (a) CANLI basket maçında iddaa pazar kodları (toplam hangi st?), (b) iddaa bri == Volkano Betradar ed eşleşmesi."""
import json, sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import ucuz_bot as U, iyms_kars as IK
E = U.SI.get("https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true", timeout=15).json().get("data", {}).get("events", [])
canli = []
for e in E:
    d = U.SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{e['i']}", timeout=10).json().get("data") or {}
    sc = d.get("sc") or {}
    if (sc.get("ht") or {}).get("c") is not None and ((sc["ht"].get("c") or 0) + ((sc.get("at") or {}).get("c") or 0)) > 0:
        canli.append((e, d))
print("iddaa basket listede", len(E), "· skoru olan (gerçekten oynanan)", len(canli))
for e, d in canli[:2]:
    print(f"\n{e['hn']} - {e['an']} | bri {e.get('bri')} | skor {d['sc']['ht'].get('c')}-{d['sc']['at'].get('c')} | sc.s {d['sc'].get('s')}")
    for m in sorted(d.get("m", []), key=lambda m: (m.get("st"), str(m.get("sov")))):
        print("   st", m.get("st"), "| sov", m.get("sov"), "| s", m.get("s"), "|", [(x.get("n"), x.get("odd")) for x in (m.get("o") or [])][:3])
v, fx = IK._vk_fx()
r = v.get("Offer/GetFixtures", [("sportId", 3), ("phaseFilter", "L"), ("dpId", v.DP_ID)])
F = (r or {}).get("f") or []
ed = {}
for f in F:
    for x in f.get("v") or []:
        if str(x.get("pn")).lower() == "betradar":
            ed[str(x.get("ed"))] = f
bri = {str(e.get("bri")): e for e in E}
ortak = set(ed) & set(bri)
print(f"\nVolkano canlı basket {len(F)} · Betradar kimlikli {len(ed)} · iddaa bri {len(bri)} · ORTAK {len(ortak)}")
for k in list(ortak)[:5]:
    f = ed[k]; e = bri[k]
    print("  ", k, "| iddaa:", e["hn"], "-", e["an"], "| Volkano:", " - ".join(p["n"] for p in f.get("p", [])), "| ai", f.get("ai"))
