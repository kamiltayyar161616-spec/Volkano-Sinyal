"""Pinnacle CANLI oranı 7M'den (ücretsiz, sınırsız) — PinnWire yerine (01.12.2026: PinnWire demo anahtarı günde ~45 istek, 429 veriyordu).
Kaynak: odds.7m.com.cn/DataByLive2/{mid}_hda.js (1X2) ve _ou.js (Alt/Üst ana çizgi), şirket 'Pinnacle Sports'.
1. ve 2. yarıdaki maçlar (7M durum 1 ve 3) okunur — PİNN 75+ ve Tüm maç.
Alt/Üst: 7M tek ana çizgi verir; gol beklentisi (λ) ondan çözülür ve skor+0.5 / skor+1.5 çizgileri için ADİL (marjsız) oran üretilir.
Arayüz pinnwire_canli ile aynı: canli(gerek) -> {mid: {ev, dep, lig, skor, ms, au, t}}, rapor()."""
import json, os, re, sqlite3, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
SXL = "https://js-live.7mdt.com/datafile/sxl.js"
AD = "https://data.7mdt.com/goaldata/en/{}.js"
HDA = "https://odds.7m.com.cn/DataByLive2/{}_hda.js?f={}"
OU = "https://odds.7m.com.cn/DataByLive2/{}_ou.js?f={}"
GMT8 = timezone(timedelta(hours=8))
ARALIK = 20            # aynı maçın oranını en fazla 20 sn'de bir oku
ARALIK_ONC = 5         # 01.12: öncelikli maçlar (Bingo'da 70. dk+ eşleşmiş) 5 sn'de bir (ölçüm: 7M gecikmesi medyan 19 sn, bizim payımızı kısalt)
TAZE = 600             # Pinnacle kaydı en fazla 10 dk eski olabilir
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.7msport.com/"})
_d = {"at": None, "hata": None, "istek_gun": None, "istek": 0, "kota": "sınırsız", "anahtar": "7M (ücretsiz)", "sport": "futbol",
      "mac": 0, "ornek": None, "E": {}, "son": {}}
_ad = {}
GLOG = os.path.join(KOK, "data", "bingo", "pin7m_gecikme.jsonl")    # 01.12: yeni Pinnacle kaydını ilk gördüğümüz an - kayıt anı (7M + bizim okuma gecikmesi)
_kt = {}


def _t8(x):
    try:
        y, mo, d, h, mi, se = (int(v) for v in str(x).split(","))
        return datetime(y, mo, d, h, mi, se, tzinfo=GMT8).timestamp()
    except Exception:
        return None


def _get(u):
    _d["istek"] += 1
    return S.get(u, timeout=12).text


def _program():
    b = _get(SXL)
    out = {}
    for mid, arr in re.findall(r"sDt2\[(\d+)\]=\[([^\]]*)\]", b):
        f = [a if a else n for a, n in re.findall(r"'([^']*)'|(-?\d+(?:\.\d+)?)", arr)]
        try:
            if len(f) >= 9 and int(f[0]) in (1, 3):       # 01.12: 1. ve 2. yarı (PİNN Tüm maç); devre arası (2) yok
                out[int(mid)] = (int(f[1]), int(f[2]))
        except ValueError:
            continue
    return out


def _adlar(mid):
    if mid in _ad:
        return _ad[mid]
    try:
        b = _get(AD.format(mid))
    except Exception:
        return None
    g = lambda k: (re.search(rf"{k}\s*=\s*'((?:[^'\\]|\\.)*)'", b) or [None, ""])[1].replace("\\'", "'")
    r = (g("d_ta"), g("d_tb"), g("d_mn"))
    if r[0] and r[1]:
        _ad[mid] = r
        return r
    return None


SIRKETLER = ("Pinnacle Sports", "SBOBET")     # 01.12: SBOBET de aynı 7M dosyalarından (NowGoal www kapalı)
_SE = {"SBOBET": {}}                           # şirket -> {mid: maç}; Pinnacle'ınki _d["E"]


def _son(url, mid, alanlar, sirket="Pinnacle Sports", b=None):
    """şirket bloğunun skorlu (canlı) EN SON kaydı: (t, p1, p2, p3, g1, g2). b verilirse dosya yeniden indirilmez."""
    b = b if b is not None else _get(url.format(mid, int(time.time() * 1000)))
    for blk in re.split(r"p\['\d+'\]\s*=\s*", b)[1:]:
        if f"'name':'{sirket}'" not in blk[:120]:
            continue
        best = None
        for e in re.findall(r"\{([^{}]*'dt':[^{}]*)\}", blk):
            g = dict(re.findall(r"'(\w+)':'([^']*)'", e)); sk = re.findall(r"\d+", g.get("score", ""))
            t = _t8(g.get("dt"))
            try:
                p = tuple(float(g[k]) for k in alanlar)
            except (KeyError, ValueError):
                continue
            if t and len(sk) >= 2 and (best is None or t > best[0]):
                best = (t, *p, int(sk[0]), int(sk[1]))
        return best
    return None


def _mac(mid, skor):
    try:
        return _mac_(mid, skor)
    except Exception as e:                           # tek maçın zaman aşımı turu bozmasın
        _d["mac_hata"] = _d.get("mac_hata", 0) + 1
        _d["son_hata"] = f"{type(e).__name__}"
        return None


def _mac_(mid, skor):
    """dosyalar BİR KEZ indirilir; her şirket için ayrı sonuç: {şirket: maç | None}"""
    a = _adlar(mid)
    if not a:
        return None
    bh = _get(HDA.format(mid, int(time.time() * 1000)))
    bo = _get(OU.format(mid, int(time.time() * 1000)))
    return {s_: _sirket_mac(a, skor, bh, bo, s_) for s_ in SIRKETLER}


def _sirket_mac(a, skor, bh, bo, sirket):
    import pin_canli as PC
    ms, au, kt = {}, {}, None
    h = _son(HDA, None, ("p1", "p2", "p3"), sirket, bh)
    if h and (h[4], h[5]) == skor and time.time() - h[0] <= TAZE and min(h[1:4]) > 1:
        ms = {"1": h[1], "X": h[2], "2": h[3]}
        kt = h[0]
    o = _son(OU, None, ("p3", "p1", "p2"), sirket, bo)           # p3 çizgi, p1 üst, p2 alt
    if o and (o[4], o[5]) == skor and time.time() - o[0] <= TAZE:
        kt = max(kt or 0, o[0])
        gol = sum(skor)
        try:
            lam = PC._lam(o[1], gol, o[2], o[3])
            for cz in (gol + 0.5, gol + 1.5, gol + 2.5):
                pu = 1 / PC._ust_adil(cz, gol, lam)
                if 0.01 < pu < 0.99:
                    au[cz] = {"ust": round(1 / pu, 3), "alt": round(1 / (1 - pu), 3)}
        except Exception:
            pass
    if not ms and not au:
        return None
    return {"ev": a[0], "dep": a[1], "lig": a[2], "skor": skor, "ms": ms, "au": au, "t": time.time(), "kt": kt}    # kt: Pinnacle'ın 7M'deki son kayıt anı


def canli(gerek=True, aralik=None, oncelik=(), sirket="Pinnacle Sports"):
    """sirket='SBOBET': indirme yapmaz, Pinnacle turunda aynı dosyalardan çözülen SBOBET maçlarını döner"""
    if sirket != "Pinnacle Sports":
        return dict(_SE.get(sirket, {}))
    bugun = datetime.now(timezone.utc).date().isoformat()
    if _d["istek_gun"] != bugun:
        _d.update(istek_gun=bugun, istek=0)
    if gerek:
        try:
            P = _program()
            _d["n2"] = len(P)
            yap = [(mid, sk) for mid, sk in P.items() if time.time() - _d["son"].get(mid, 0) >= (ARALIK_ONC if mid in oncelik else ARALIK)]
            for mid, _ in yap:
                _d["son"][mid] = time.time()
            with ThreadPoolExecutor(8) as ex:
                for (mid, sk), rr in zip(yap, ex.map(lambda z: _mac(*z), yap)):
                    rr = rr or {}
                    for s_ in SIRKETLER[1:]:
                        if rr.get(s_):
                            _SE[s_][mid] = rr[s_]
                        elif mid in _SE[s_] and _SE[s_][mid]["skor"] != sk:
                            del _SE[s_][mid]
                    r = rr.get("Pinnacle Sports")
                    if r:
                        _d["E"][mid] = r
                        if r.get("kt") and r["kt"] != _kt.get(mid):
                            if mid in _kt:
                                try:
                                    with open(GLOG, "a") as f:
                                        f.write(json.dumps({"t": round(time.time()), "mid": mid, "yas": round(time.time() - r["kt"], 1)}) + "\n")
                                except Exception:
                                    pass
                            _kt[mid] = r["kt"]
                    elif mid in _d["E"] and _d["E"][mid]["skor"] != sk:
                        del _d["E"][mid]                     # skor değişti, oran henüz yok
            for k in [k for k in _d["E"] if k not in P]:
                del _d["E"][k]                               # 2. yarıda değil / bitti
            for s_ in SIRKETLER[1:]:
                for k in [k for k in _SE[s_] if k not in P]:
                    del _SE[s_][k]
            _d.update(at=time.time(), hata=None)
            _d["ornek"] = _d["ornek"] or (str(next(iter(_d["E"].values())))[:300] if _d["E"] else None)
        except Exception as e:
            _d["hata"] = f"{type(e).__name__}: {str(e)[:150]}"
    _d["mac"] = len(_d["E"])
    return dict(_d["E"])


def rapor(sirket="Pinnacle Sports"):
    r = {k: _d[k] for k in ("at", "hata", "istek_gun", "istek", "kota", "anahtar", "sport", "mac", "ornek")}
    if sirket != "Pinnacle Sports":
        r["mac"] = len(_SE.get(sirket, {}))
    return r


if __name__ == "__main__":
    t0 = time.time()
    E = canli(True)
    print(f"2. yarıda 7M maç {_d.get('n2', '?')} · Pinnacle oranlı {len(E)} · {time.time() - t0:.1f} sn · istek {_d['istek']} · zaman aşımı/hata {_d.get('mac_hata', 0)}" + (f" · HATA {_d['hata']}" if _d["hata"] else ""))
    for mid, x in list(E.items())[:15]:
        print(f"  {mid} {x['ev']} - {x['dep']} [{x['lig']}] {x['skor']} · MS {x['ms']} · A/Ü {x['au']}")
    S_ = canli(sirket="SBOBET")
    print(f"\nSBOBET oranlı {len(S_)}")
    for mid, x in list(S_.items())[:10]:
        print(f"  {mid} {x['ev']} - {x['dep']} {x['skor']} · MS {x['ms']} · A/Ü {x['au']}")
