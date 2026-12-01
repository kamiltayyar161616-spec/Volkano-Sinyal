"""SBOBET CANLI — Goaloo canlı skor sayfasının veri dosyalarından (01.12.2026 kullanıcı: "SBOBET oranlarını Goaloo'dan alacağız").
Tek istekte BÜTÜN maçlar:
  /gf/data/odds/en/goal31.xml  -> 31 = SBOBET. <m> alanları: 0 maç no, 2 handikap, 6-8 maç sonucu 1/X/2 (ondalık),
                                  10 Alt/Üst çizgisi, 11 üst, 12 alt (HK oranı, +1 = ondalık)
  /gf/data/bf_us.js            -> maç no, ev, deplasman, başlama (UTC), durum (1 = 1.y, 2 = devre, 3 = 2.y, -1 = bitti), skor
Oranlar 4 sn'de, maç listesi 30 sn'de bir okunur. Arayüz eskisiyle aynı: adlar() -> [(no, ev, dep)], canli(nolar) -> {no: {...}}, rapor()."""
import re, threading, time

import requests

KOKLER = ("https://live.goaloo.live", "https://www.goaloo.com")
ODDS = "/gf/data/odds/en/goal31.xml"
BF = "/gf/data/bf_us.js"
ORAN_SN, LISTE_SN = 4, 30
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0"})
_d = {"at": None, "hata": None, "istek": 0, "mac": 0, "liste": 0, "oranli": 0, "durum": "başlamadı", "kok": 0,
      "M": {}, "O": {}, "t_o": 0, "t_m": 0}
_lock = threading.Lock()
BF_RE = re.compile(r"\[(\d{6,}),[^\[\]]*?'((?:[^'\\]|\\.)*)','((?:[^'\\]|\\.)*)','(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)','(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)',(-?\d+),(-?\d+),(-?\d+)")
M_RE = re.compile(r"<m>([^<]*)</m>")


def _al(yol):
    """çalışan adresten indir (önce son çalışan)"""
    _d["istek"] += 1
    son = None
    for k in (_d["kok"], 1 - _d["kok"]):
        try:
            r = S.get(KOKLER[k] + yol, headers={"Referer": KOKLER[k] + "/"}, timeout=6)
            if r.status_code == 200 and len(r.text) > 200 and "<!DOCTYPE" not in r.text[:300]:
                _d["kok"] = k
                return r.text
            son = f"{KOKLER[k][8:]} {r.status_code}"
        except Exception as e:
            son = f"{KOKLER[k][8:]} {type(e).__name__}"
    raise RuntimeError(son or "yok")


def _ad(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\\", "", s)).strip()


def _liste():
    t = _al(BF)
    M = {}
    for no, ev, dep, bas, yari, durum, s1, s2 in BF_RE.findall(t):
        M[no] = {"ev": _ad(ev), "dep": _ad(dep), "bas": bas, "yari": yari, "durum": int(durum), "s1": int(s1), "s2": int(s2)}
    if len(M) < 5:
        raise RuntimeError(f"maç listesi okunamadı ({len(t)} bayt)")
    _d["M"] = M; _d["t_m"] = time.time(); _d["liste"] = len(M)


def _f(x):
    try:
        v = float(x)
        return v if v > 0 else None
    except Exception:
        return None


def _oranlar():
    t = _al(ODDS)
    now = time.time()
    O = {}
    for m in M_RE.findall(t):
        a = m.split(",")
        if len(a) < 13:
            continue
        o = {"t": now}
        b1, bx, b2 = _f(a[6]), _f(a[7]), _f(a[8])
        if b1 and bx and b2 and min(b1, bx, b2) > 1:
            o["ms"] = {"1": b1, "X": bx, "2": b2}
        u, al = _f(a[11]), _f(a[12])
        try:
            cz = float(a[10])
        except Exception:
            cz = None
        if cz is not None and u and al:
            o.update(cizgi=cz, ust=round(u + 1, 3), alt=round(al + 1, 3))
        if len(o) > 1:
            O[a[0]] = o
    _d["O"] = O; _d["t_o"] = now; _d["oranli"] = len(O)


def _guncelle():
    with _lock:
        try:
            if time.time() - _d["t_m"] >= LISTE_SN:
                _liste()
            if time.time() - _d["t_o"] >= ORAN_SN:
                _oranlar()
            _d.update(at=time.time(), hata=None,
                      durum=f"Goaloo canlı · {_d['liste']} maç · SBOBET oranlı {_d['oranli']} · {KOKLER[_d['kok']][8:]}")
        except Exception as e:
            _d["hata"] = f"{type(e).__name__}: {str(e)[:100]}"


def adlar():
    """[(no, ev, dep)] — şu an Goaloo canlı listesindeki maçlar (yeni maç no önce)"""
    _guncelle()
    return sorted(((no, m["ev"], m["dep"]) for no, m in _d["M"].items() if m["ev"]), key=lambda r: -int(r[0]))


def canli(idler):
    """{no: {ms, cizgi, ust, alt, s1, s2, durum, t}} — oran dosyası 15 sn'den eskiyse boş (bayat oran kullanılmaz)"""
    _guncelle()
    out = {}
    if time.time() - _d["t_o"] > 15:
        return out
    for i in idler:
        o, m = _d["O"].get(i), _d["M"].get(i)
        if o and m and m["durum"] in (1, 2, 3):
            out[i] = dict(o, s1=m["s1"], s2=m["s2"], durum=m["durum"])
    _d["mac"] = len(out)
    return out


def rapor():
    return {"at": _d["at"], "hata": _d["hata"], "istek": _d["istek"], "mac": _d["mac"], "liste": _d["liste"],
            "durum": _d["durum"], "isim": _d["liste"], "site": KOKLER[_d["kok"]], "odds": (KOKLER[_d["kok"]] + ODDS)[8:40]}
