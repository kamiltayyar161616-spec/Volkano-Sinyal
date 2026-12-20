"""YAMA14 (20.12): Volkano maç eşleştirme — isimle bulunamazsa BETRADAR numarasıyla (iddaa bri = Volkano Betradar ed).
'Volkano'da maç bulunamadı' (NEC, Badalona U19, Zira, Atletico U19...) kaçaklarını kapatır. İsim eşleşmesi önce denenir, değişmez."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA14" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '''    pz, e, m = joe._vk_pazarlar(ev, dep, ko, ham=True)
    if not pz:
        return None, "Volkano'da maç bulunamadı"
'''
b = '''    pz, e, m = joe._vk_pazarlar(ev, dep, ko, ham=True)
    if not pz:
        pz, e, m = _vk_betradar(k)                     # YAMA14: isimle yoksa Betradar numarasıyla
    if not pz:
        return None, "Volkano'da maç bulunamadı"
'''
assert s.count(a) == 1, "bulunamadı: _bahis"
s = s.replace(a, b)
a2 = "def _bahis(k):\n"
yeni = '''_BR = {"t": 0, "ed": {}, "bri": {}}


def _vk_betradar(k):
    """YAMA14: iddaa maçının Betradar numarası (canlı detay 'bri') -> Volkano canlı fikstürü (Betradar 'ed') -> pazarlar.
    joe._vk_pazarlar(ham=True) ile aynı biçim: (pazarlar, olay, fikstür) ya da (None, None, None)"""
    try:
        iid = k.get("iid")
        if iid not in _BR["bri"]:
            import ucuz_bot as U
            d = U.SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{iid}", timeout=8).json().get("data") or {}
            _BR["bri"][iid] = str(d.get("bri") or "")
        bri = _BR["bri"][iid]
        if not bri:
            return None, None, None
        import iyms_kars as IK
        v, _ = IK._vk_fx()
        if time.time() - _BR["t"] > 20 or bri not in _BR["ed"]:
            F = (v.get("Offer/GetFixtures", [("sportId", 1), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
            ed = {}
            for f in F:
                for x in f.get("v") or []:
                    if str(x.get("pn")).lower() == "betradar" and x.get("ed"):
                        ed[str(x.get("ed"))] = f
            _BR.update(t=time.time(), ed=ed)
        f = _BR["ed"].get(bri)
        if not f:
            return None, None, None
        i = f.get("ai")
        d = v.get("Offer/GetEventMarkets", [("eventIds", i), ("dpId", v.DP_ID)])
        e = d[0] if isinstance(d, list) and d else d
        out = {}
        for pz in (e or {}).get("m", []):
            x = out.setdefault(str(pz.get("id")), {})
            pm = {kk: pz[kk] for kk in pz if kk != "b"}
            for b in pz.get("b", []):
                try:
                    od = float(b.get("od"))
                except (TypeError, ValueError):
                    continue
                bl = b.get("bl")
                try:
                    bl = "" if bl in (None, "") else str(float(bl))
                except (TypeError, ValueError):
                    bl = str(bl)
                x.setdefault(bl, {})[str(b.get("n")).strip().upper().replace(" ", "")] = {"od": od, "b": b, "m": pm}
        P = f.get("p") or []
        ad = [(x.get("n") or x.get("name") or "") if isinstance(x, dict) else str(x) for x in (P if isinstance(P, list) else [P])]
        m = {"ai": i, "baslama": f.get("sd"), "lig_id": f.get("lei") or f.get("li"), "ev": ad[0] if ad else "?", "dep": ad[1] if len(ad) > 1 else "?",
             "spor_id": 1}
        log("BETRADAR eşleşme", k.get("mac"), "->", f"{m['ev']} - {m['dep']}", f"(bri {bri})")
        return (out or None), e, m
    except Exception as ex:
        log("Betradar eşleşme hatası", k.get("mac"), repr(ex)[:150])
        return None, None, None


def _bahis(k):
'''
assert s.count(a2) == 1
s = s.replace(a2, yeni)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA14: Betradar eşleşme]', 1)
open(p, "w").write(s)
print("YAMA14 OK")
