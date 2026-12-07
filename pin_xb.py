"""Pinnacle canlı (PC toplayıcı: data/pin_full/canli.json) × 1xBet canlı (LiveFeed) — anlık karşılaştırma. Sadece okur, kayıt/bahis yok.
Her eşleşen maçta MS 1/X/2 ve maç Alt/Üst çizgileri: Pinnacle marjsız adil oran vs 1xBet oranı.
Fark = 1xBet / Pinnacle adil - 1  (pozitif = 1xBet Pinnacle'a göre fazla veriyor).
Skor iki tarafta farklıysa ⚠ (biri gol/kartı henüz işlememiş) — o satırlar ayrıca listelenir.
  python3 pin_xb.py            (eşik %3)
  python3 pin_xb.py 0          (bütün satırlar)"""
import json
import re
import sys
import time
import urllib.request
from difflib import SequenceMatcher

import pin_ani as P

XB = "https://1xbet.mobi/service-api/LiveFeed"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36", "Accept": "application/json, text/plain, */*"}
ESIK = 0.03
_STOP = {"fc", "sc", "cf", "cd", "ac", "fk", "nk", "afc", "club", "ud", "sd", "if", "bk", "sk", "the", "de", "al", "el", "united", "city",
         "sporting", "athletic", "atletico", "real", "deportivo", "cs", "as", "us", "sv", "tsv", "vfb", "vfl", "ks", "rc"}


def _xb(path):
    with urllib.request.urlopen(urllib.request.Request(XB + path, headers=UA), timeout=20) as f:
        return json.loads(f.read().decode("utf-8", "replace"))


def _nz(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(w for w in re.sub(r"[^a-z0-9]+", " ", s).split() if w not in _STOP)


def _benz(a, b):
    a, b = _nz(a), _nz(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 0.95
    r = SequenceMatcher(None, a, b).ratio()
    A, B = [w for w in a.split() if len(w) >= 3], [w for w in b.split() if len(w) >= 3]
    if A and B:
        ort = sum(1 for x in A if any(x == y or SequenceMatcher(None, x, y).ratio() >= 0.85 for y in B))
        r = max(r, 0.9 * ort / min(len(A), len(B)))
    return r


def _ek(s):
    s = (s or "").lower()
    return {k for k in ("u19", "u20", "u21", "u23", "women", "(w)", "reserves", " ii", " b") if k in s}


def xb_canli():
    V = _xb("/Get1x2_VZip?sports=1&count=500&lng=en&mode=4&country=1&getEmpty=true&noFilterBlockEvent=true").get("Value") or []
    out = []
    for g in V:
        if not g.get("O1") or not g.get("O2") or any(k in (g.get("L") or "") for k in ("Cyber", "eSports", "Esports", "Short Football", "FIFA", "Statistics", "Alternative", "Specials")):
            continue
        sc = g.get("SC") or {}
        fs = sc.get("FS") or {}
        out.append({"I": g["I"], "ev": g["O1"], "dep": g["O2"], "lig": g.get("L") or "",
                    "skor": (int(fs.get("S1") or 0), int(fs.get("S2") or 0)), "sn": sc.get("TS")})
    return out


def xb_oranlar(i):
    G = _xb(f"/GetGameZip?id={i}&lng=en&isSubGames=true&GroupEvents=true&countevents=300&grMode=4&partner=1&topGroups=&marketType=1").get("Value") or {}
    O = {}
    for ge in G.get("GE") or []:
        for a in ge.get("E") or []:
            for o in a:
                if not o.get("C"):
                    continue
                t, gr = o.get("T"), ge.get("G")
                if gr == 1 and t in (1, 2, 3):
                    O[("moneyline", {1: "home", 2: "draw", 3: "away"}[t], None)] = o["C"]
                elif gr == 17 and t in (9, 10) and o.get("P") is not None:
                    O[("total", "over" if t == 9 else "under", float(o["P"]))] = o["C"]
    sc = G.get("SC") or {}
    fs = sc.get("FS") or {}
    return O, (int(fs.get("S1") or 0), int(fs.get("S2") or 0)), sc.get("TS")


def pin_canli():
    alindi, M, O = P.oku("canli")
    out = []
    for mid, b in M.items():
        try:
            ev, dep = b["mac"].split(" - ", 1)
        except ValueError:
            continue
        D = {}
        for k, v in O.items():
            if k[0] != mid or k[1] != 0 or k[3] not in ("", None):
                continue
            if k[2] == "moneyline":
                D[("moneyline", k[4], None)] = v
            elif k[2] == "total" and k[5] is not None:
                D[("total", k[4], float(k[5]))] = v
        if D:
            out.append({"mac": b["mac"], "ev": ev, "dep": dep, "lig": b.get("lig") or "", "skor": tuple((b.get("skor") or (0, 0))[:2]), "D": D})
    return alindi, out


def adil(D):
    """Pinnacle marjsız: MS 3'lü, Alt/Üst her çizgi 2'li normalize"""
    F = {}
    ms = {k: v for k, v in D.items() if k[0] == "moneyline"}
    if len(ms) == 3:
        t = sum(1 / v for v in ms.values())
        F.update({k: v * t for k, v in ms.items()})
    for L in {k[2] for k in D if k[0] == "total"}:
        o, u = D.get(("total", "over", L)), D.get(("total", "under", L))
        if o and u:
            t = 1 / o + 1 / u
            F[("total", "over", L)], F[("total", "under", L)] = o * t, u * t
    return F


def ad(k):
    if k[0] == "moneyline":
        return {"home": "MS 1", "draw": "MS X", "away": "MS 2"}[k[1]]
    return f"{k[2]:g} {'Üst' if k[1] == 'over' else 'Alt'}"


def main():
    global ESIK
    if __name__ == "__main__" and len(sys.argv) > 1:
        ESIK = float(sys.argv[1]) / 100
    alindi, PL = pin_canli()
    yas = int(time.time() - alindi) if alindi else None
    XL = xb_canli()
    print(f"Pinnacle canlı {len(PL)} maç (veri {yas} sn önce) · 1xBet canlı {len(XL)} maç")
    E = []
    for p in PL:
        en = None
        for x in XL:
            if _ek(p["mac"]) != _ek(x["ev"] + " " + x["dep"]):
                continue
            s1, s2 = _benz(p["ev"], x["ev"]), _benz(p["dep"], x["dep"])
            if s1 >= 0.5 and s2 >= 0.5 and s1 + s2 >= 1.3 and (en is None or s1 + s2 > en[0]):
                en = (s1 + s2, x)
        if en:
            E.append((p, en[1]))
    print(f"eşleşen {len(E)} maç\n")
    S, marj = [], []
    for p, x in E:
        try:
            XO, xsk, sn = xb_oranlar(x["I"])
        except Exception as e:
            print("1xBet oran alınamadı", x["ev"], type(e).__name__)
            continue
        time.sleep(0.3)
        F = adil(p["D"])
        dk = f"{int(sn) // 60}'" if sn else "?"
        ayni = tuple(p["skor"]) == tuple(xsk)
        ms = [XO.get(("moneyline", s, None)) for s in ("home", "draw", "away")]
        if all(ms):
            marj.append(sum(1 / v for v in ms) - 1)
        for k, f in F.items():
            o = XO.get(k)
            if not o:
                continue
            fark = o / f - 1
            S.append((fark, p["mac"], dk, p["skor"], xsk, ayni, ad(k), p["D"][k], round(f, 2), o))
    S.sort(key=lambda r: -r[0])
    if marj:
        print(f"1xBet canlı MS marjı ort %{100 * sum(marj) / len(marj):.1f}\n")
    print(f"{'FARK':>6}  {'MAÇ':<34} {'DK':>4} {'SKOR':<9} {'BAHİS':<9} {'PIN':>6} {'ADİL':>6} {'1XBET':>6}")
    for fark, mac, dk, ps, xs, ayni, b, po, f, o in S:
        if fark < ESIK:
            break
        sk = f"{ps[0]}-{ps[1]}" if ayni else f"⚠P{ps[0]}-{ps[1]}/X{xs[0]}-{xs[1]}"
        print(f"{100 * fark:+5.1f}%  {mac[:34]:<34} {dk:>4} {sk:<9} {b:<9} {po:>6} {f:>6} {o:>6}")
    n = sum(1 for r in S if r[0] >= ESIK)
    print(f"\n{len(S)} satır karşılaştırıldı · 1xBet Pinnacle adilinden %{100 * ESIK:g}+ fazla veren {n} satır"
          f" (⚠ skor farklı: {sum(1 for r in S if r[0] >= ESIK and not r[5])})")


if __name__ == "__main__":
    main()
