"""07.12 kullanıcı: bir canlı maçta Volkano ve Admiral canlı oranları (MS + Alt/Üst) — 7M büro uzlaşısı ve 1xBet ile yan yana. Sadece okur.
  python3 vk_adm_canli.py <takım adı parçası>"""
import json
import sys
import time
from datetime import datetime, timedelta, timezone

import admiral_kesif as AK
import cok_buro as CB
import pin_xb as X


def volkano(ta, tb, ko):
    import joe
    pz = joe._vk_pazarlar(ta, tb, ko.timestamp()) or {}
    return pz


def admiral(ta, tb):
    now = datetime.now(timezone.utc)
    E = []
    for skip in (0, 25, 50, 75):
        s, t = AK._get(f"{AK.A}/api/offer/getEventsStartingSoonFilterSelections/?sportId=1&topN=25&skipN={skip}&isLive=true"
                       f"&dateFrom={now - timedelta(hours=3):%Y-%m-%dT%H:%M:%S}.000&dateTo={now + timedelta(hours=1):%Y-%m-%dT%H:%M:%S}.000"
                       f"&eventMappingTypes=1,2,3,4,5&pageId=35")
        try:
            L = [e for e in json.loads(t) if isinstance(e, dict)]
        except ValueError:
            break
        E += L
        if len(L) < 25:
            break
    en = None
    for e in E:
        n = e.get("name") or ""
        if " - " not in n:
            continue
        a, b = n.split(" - ", 1)
        s1, s2 = X._benz(ta, a), X._benz(tb, b)
        if s1 >= 0.5 and s2 >= 0.5 and s1 + s2 >= 1.3 and (en is None or s1 + s2 > en[0]):
            en = (s1 + s2, e)
    if not en:
        return None, len(E)
    e = en[1]
    s, t = AK._get(f"{AK.A}/api/offer/betsAndGroups/{e.get('sportId', 1)}/{e.get('regionId')}/{e.get('competitionId')}/{e.get('id')}")
    try:
        D = json.loads(t)
    except ValueError:
        return {"ad": e.get("name"), "hata": t[:200]}, len(E)
    bets = D.get("bets") if isinstance(D, dict) else D
    return {"ad": e.get("name"), "bets": AK._bets_ozet(bets if isinstance(bets, list) else [])}, len(E)


def main(q):
    m = CB.bul_7m(q)
    if not m:
        print("7M'de yok"); return
    i, ta, tb, mn, x = m
    print("=" * 20, "UZLAŞI + 1XBET", "=" * 20)
    CB.main(q)
    print("\n" + "=" * 20, "VOLKANO", "=" * 20)
    try:
        pz = volkano(ta, tb, x["ko"])
        if not pz:
            print("Volkano'da eşleşmedi")
        for pid, L in list(pz.items())[:40]:
            print(f"pazar {pid}: " + " | ".join(f"{c or '-'}: " + " ".join(f"{s}={o}" for s, o in d.items()) for c, d in list(L.items())[:8]))
    except Exception as e:
        print("Volkano hata", type(e).__name__, str(e)[:150])
    print("\n" + "=" * 20, "ADMIRAL", "=" * 20)
    try:
        a, n = admiral(ta, tb)
        print(f"Admiral canlı liste {n} maç")
        if not a:
            print("Admiral'da eşleşmedi")
        elif a.get("hata"):
            print(a["ad"], a["hata"])
        else:
            print(a["ad"])
            for b in a["bets"]:
                ad = str(b.get("betTypeName") or "")
                if any(k in ad.lower() for k in ("ishod", "konačan", "konacan", "ukupno", "golova", "dupla", "1x2", "tim")) or b["n"] in (2, 3):
                    print(f"  {b.get('betTypeId')} {ad} {b.get('sBV') or ''}: " + " ".join(f"{s}={o}" for s, o in b["sec"]))
    except Exception as e:
        print("Admiral hata", type(e).__name__, str(e)[:150])


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]) or "Qarabag")
