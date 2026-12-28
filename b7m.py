"""7M basketbol CANLI oranlar (SADECE OKUR).
  px-js-basket.7mdt.com/odds/comlive_{büro}.js : bOdds[büro][maç] = {"MB":{id:[evHK, depHK, "zaman(UTC+8)", ...]},
                                                   "HB":{id:[evHK, depHK, zaman, handikap, ...]}, "TP":{id:[üstHK, altHK, zaman, çizgi, ...]}}
  Aktif bürolar (28.12 tarama): 3, 4, 8, 9.  Takım adları: bdata.7msport.com/analyse/en/{maç}.shtml (maç başına bir kez)
  python3 b7m.py kesif"""
import json, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

BUROLAR = (3, 4, 8, 9)
ODDS = "https://px-js-basket.7mdt.com/odds/comlive_{}.js?{}"
ANALIZ = "https://bdata.7msport.com/analyse/en/{}.shtml"
CN = timezone(timedelta(hours=8))
AD = {}


def _get(url, ref="https://bodds.lucksport.com/"):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": ref})
    with urllib.request.urlopen(r, timeout=15) as f:
        return f.read().decode("utf-8", "replace")


def _yas(s):
    try:
        return time.time() - datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CN).timestamp()
    except Exception:
        return 1e9


def oranlar():
    """{maç: {büro: {"MS": (ev, dep, yaş_sn), "TP": (çizgi, üst, alt, yaş_sn)}}}  (ondalık oran)"""
    out = {}
    for b in BUROLAR:
        try:
            t = _get(ODDS.format(b, int(time.time() * 1000)))
        except Exception:
            continue
        for mid, js in re.findall(r"bOdds\[\d+\]\[(\d+)\]\s*=\s*(\{.*?\});", t):
            try:
                d = json.loads(re.sub(r"([{,])(\d+):", r'\1"\2":', js))
            except ValueError:
                continue
            x = out.setdefault(int(mid), {}).setdefault(b, {})
            for v in (d.get("MB") or {}).values():
                x["MS"] = (1 + float(v[0]), 1 + float(v[1]), _yas(v[2]))
            for v in (d.get("TP") or {}).values():
                x["TP"] = (float(v[3]), 1 + float(v[0]), 1 + float(v[1]), _yas(v[2]))
    return out


def ad(mid):
    """(ev, dep, lig) — analiz sayfasının başlığından, maç başına bir kez"""
    if mid in AD:
        return AD[mid]
    r = None
    try:
        h = _get(ANALIZ.format(mid), ref="https://basket.7msport.com/")
        t = re.search(r"<title>(.*?)</title>", h, re.S | re.I)
        t = re.sub(r"\s+", " ", t.group(1)).strip() if t else ""
        bas = t.split("_Analyse")[0]
        if " VS " in bas:
            ev, dep = bas.split(" VS ", 1)
            r = (ev.strip(), dep.strip(), t)
    except Exception:
        pass
    AD[mid] = r
    return r


if __name__ == "__main__" and sys.argv[1:2] == ["kesif"]:
    O = oranlar()
    taze = {m: v for m, v in O.items() if any(x.get("MS", (0, 0, 1e9))[2] < 900 for x in v.values())}
    print(f"maç {len(O)} · son 15 dk'da MS güncellenen {len(taze)}")
    for mid, v in list(taze.items())[:8]:
        print(f"\n{mid} {ad(mid)}")
        for b, x in v.items():
            print(f"  büro {b}: MS {tuple(round(y, 2) for y in x.get('MS', ()))}  TP {tuple(round(y, 2) for y in x.get('TP', ()))}")
