"""BasketOracle PİYASA katmanı (30.12) — Flashscore oran karşılaştırması. SADECE OKUR, tahmini etkilemez.
Şirket: bet365 (yoksa SIRKET sırasındaki ilk büro) · Piyasa = bütün büroların marjsız MEDYANI · iddaa = SAHA on_basket.db kaydı (varsa).
Ayarlar: EN_AZ_BURO=3 (bir çizgide daha az büro varsa piyasa yüzdesi yazılmaz) · oran önbelleği 120 sn · maç listesi 300 sn
Handikap h = EV SAHİBİ handikabı: -5.5 -> ev 6+ farkla kazanır."""
import json, os, re, sqlite3, time, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from statistics import median

KOK = os.path.dirname(os.path.abspath(__file__))
KAYIT = os.path.join(KOK, "piyasa_kayit")
IDD_DB = os.environ.get("SAHA_ON_BASKET", "/root/Volkano-Sinyal/data/on_basket.db")
SIRKET = ("bet365", "unibet", "betfair", "william hill", "bwin", "1xbet")
EN_AZ_BURO, ORAN_SN, LISTE_SN = 3, 120, 300
LISTE = ("https://global.flashscore.ninja/2/x/feed/f_3_0_3_en_1", "https://global.flashscore.ninja/2/x/feed/f_3_1_3_en_1")
ORAN = "https://global.ds.lsapp.eu/odds/pq_graphql?_hash=oce&eventId={}&projectId=2&geoIpCode={}&geoIpSubdivisionCode={}"
BASLIK = {"User-Agent": "Mozilla/5.0", "x-fsign": "SW9D1eZo"}
ULKE = (("GB", "GBENG"), ("DE", "DEBE"), ("PL", "PL14"))
KAPSAM = ("FULL_TIME_OVER_TIME", "FULL_TIME")
_STOP = {"bc", "bk", "kk", "sk", "bkk", "basket", "basketball", "club", "the", "de", "fc", "cb", "women", "w", "k"}
_L = {"t": 0, "v": []}
_O = {}


def _al(u, sn=8):
    with urllib.request.urlopen(urllib.request.Request(u, headers=BASLIK), timeout=sn) as f:
        return f.read().decode("utf-8", "replace")


# ---------- isim eşleme (uzlasi_basket.py ile aynı)
def _nz(s):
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
        r = max(r, 0.9 * sum(1 for x in A if any(x == y or SequenceMatcher(None, x, y).ratio() >= 0.85 for y in B)) / min(len(A), len(B)))
    return r


def _bul(ev, dep, ko, L):
    """L: [(ev, dep, saat, veri)] · saat biliniyorsa ±3 saat"""
    en = None
    for e2, d2, t2, x in L:
        if ko and t2 and abs(t2 - ko) > 3 * 3600:
            continue
        a, b = _benz(ev, e2), _benz(dep, d2)
        if min(a, b) >= 0.5 and (a + b) / 2 >= 0.65 and (en is None or a + b > en[0]):
            en = (a + b, x)
    return en[1] if en else None


def _liste():
    if time.time() - _L["t"] < LISTE_SN and _L["v"]:
        return _L["v"]
    out = []
    for u in LISTE:
        try:
            t = _al(u)
        except Exception as e:
            print("[PİYASA] liste hata", repr(e)[:90]); continue
        x = {}
        for p in t.split("¬") + ["~AA÷"]:
            k, _, v = p.partition("÷")
            if k == "~AA":
                if x.get("AE") and x.get("AF"):
                    out.append((x["AE"], x["AF"], int(x["AD"]) if (x.get("AD") or "").isdigit() else 0, (x["id"], x.get("AB"))))
                x = {"id": v}
            elif k in ("AB", "AD", "AE", "AF"):
                x[k] = v
    if out:
        _L.update(t=time.time(), v=out)
    return _L["v"]


# ---------- oranlar
def _coz(d):
    """bir ülkenin cevabı -> {büro: {"ms": (ev, dep), "ah": {h: (ev, dep)}, "ou": {L: (üst, alt)}}}"""
    B = {b["bookmaker"]["id"]: b["bookmaker"]["name"] for b in (d.get("settings") or {}).get("bookmakers") or []}
    O = d.get("odds") or []
    ev = next((o["odds"][0].get("eventParticipantId") for o in O if o.get("bettingType") == "HOME_AWAY" and o.get("odds")), None)
    R = {}
    for o in sorted(O, key=lambda o: o.get("bettingScope") != "FULL_TIME"):          # uzatma dahil olan sonra gelir, üstüne yazar
        tip = o.get("bettingType")
        if o.get("bettingScope") not in KAPSAM or tip not in ("HOME_AWAY", "ASIAN_HANDICAP", "OVER_UNDER"):
            continue
        T = {}
        for x in o.get("odds") or []:
            if not x.get("active"):
                continue
            try:
                od = float(x.get("value"))
                h = 0.0 if tip == "HOME_AWAY" else float((x.get("handicap") or {}).get("value"))
            except (TypeError, ValueError):
                continue
            if od <= 1.01:
                continue
            if tip == "OVER_UNDER":
                T.setdefault(h, {})[{"OVER": 0, "UNDER": 1}.get(x.get("selection"), 2)] = od
            elif ev:
                bizim = x.get("eventParticipantId") == ev
                T.setdefault(h if bizim or not h else -h, {})[0 if bizim else 1] = od     # dep +5.5 = ev -5.5
        T = {h: (v[0], v[1]) for h, v in T.items() if 0 in v and 1 in v}
        if T:
            r = R.setdefault(B.get(o.get("bookmakerId")) or str(o.get("bookmakerId")), {})
            if tip == "HOME_AWAY":
                r["ms"] = T.get(0.0)
            else:
                r["ah" if tip == "ASIAN_HANDICAP" else "ou"] = T
    return R


def _burolar(eid):
    def bir(g):
        try:
            return _coz(json.loads(_al(ORAN.format(eid, *g)))["data"]["findOddsByEventId"])
        except Exception as e:
            print("[PİYASA] oran hata", g[0], repr(e)[:90]); return {}
    R = {}
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(bir, ULKE):
            for ad, v in r.items():
                for k, x in v.items():
                    R.setdefault(ad, {}).setdefault(k, x)
    return R


def _p(o):
    return (1 / o[0]) / (1 / o[0] + 1 / o[1])                     # marjsız ilk taraf


def _yuzde(T, h):
    """büronun h çizgisindeki marjsız yüzdesi (çizgi yoksa en çok 3 sayı aralıklı iki komşu arasında doğrusal)"""
    if h in T:
        return _p(T[h])
    a, b = max((x for x in T if x < h), default=None), min((x for x in T if x > h), default=None)
    if a is None or b is None or b - a > 3:
        return None
    return _p(T[a]) + (_p(T[b]) - _p(T[a])) * (h - a) / (b - a)


def _merdiven(R, k, s, adet, adim):
    """piyasanın gerçek çizgisi + çevresinde büroların verdiği yarım çizgiler"""
    D = [v[k] for v in R.values() if v.get(k)]
    if not D:
        return None
    satir = {}
    for h in sorted({x for T in D for x in T if x % 1 == 0.5}):
        P = [p for p in (_yuzde(T, h) for T in D) if p is not None]
        if len(P) >= EN_AZ_BURO:
            satir[h] = (median(P), len(P))
    if not satir:
        return None
    ana = min(satir, key=lambda h: abs(satir[h][0] - 0.5))
    sec = [ana]
    for yon in (-1, 1):
        son, n = ana, 0
        for h in sorted((x for x in satir if (x - ana) * yon > 0), key=lambda x: abs(x - ana)):
            if abs(h - son) >= adim and n < adet:
                sec.append(h); son = h; n += 1
    S = R.get(s, {}).get(k) or {}
    # gerçek çizgi: %50'nin geçtiği yer (komşu iki satır arasında)
    X, g = sorted(satir), ana
    for a, b in zip(X, X[1:]):
        pa, pb = satir[a][0], satir[b][0]
        if (pa - .5) * (pb - .5) <= 0 and pa != pb and b - a <= 3:
            g = a + (pa - .5) * (b - a) / (pa - pb); break
    sana = min(S, key=lambda h: abs(_p(S[h]) - .5)) if S else None
    return {"gercek": round(g, 1), "ana": ana, "buro": len(D),
            "sirket": {"cizgi": sana, "o1": S[sana][0], "o2": S[sana][1]} if S else None,
            "satir": [{"h": h, "p": round(satir[h][0] * 100, 1), "n": satir[h][1],
                       "o1": S[h][0] if h in S else None, "o2": S[h][1] if h in S else None} for h in sorted(sec)]}


def _iddaa(ev, dep, ko):
    try:
        c = sqlite3.connect(f"file:{IDD_DB}?mode=ro", uri=True, timeout=5)
        try:
            out = {}
            for tab, k, a, b in (("snap", "ou", "ust", "alt"), ("ah", "ah", "o1", "o2")):
                Q = c.execute(f"SELECT mac, ko, cizgi, {a}, {b}, t FROM {tab} WHERE ko BETWEEN ? AND ? ORDER BY t", (ko - 5400, ko + 5400)).fetchall()
                L = [(*(m.split(" - ", 1) + [""])[:2], k2, (L_, o1, o2, t)) for m, k2, L_, o1, o2, t in reversed(Q)]
                x = _bul(ev, dep, ko, L)
                if x:
                    out[k] = {"cizgi": x[0], "o1": x[1], "o2": x[2], "t": x[3]}
            return out
        finally:
            c.close()
    except Exception as e:
        print("[PİYASA] iddaa kaydı okunamadı", repr(e)[:90]); return {}


def _dosya(mid):
    return os.path.join(KAYIT, re.sub(r"\D", "", str(mid)) + ".json")


def piyasa(mid, ev, dep, ko):
    """ko: başlama (UTC epoch). Maç başladıysa sadece daha önce kaydedilmiş maç öncesi oran döner."""
    mid, ko = str(mid), int(ko or 0)
    c = _O.get(mid)
    if c and time.time() - c[0] < ORAN_SN:
        return c[1]
    basladi = bool(ko) and time.time() >= ko
    out = None
    if basladi:
        try:
            out = dict(json.load(open(_dosya(mid))), durum="maç öncesi son kayıt")
        except Exception:
            out = {"var": False, "neden": "Maç başladı, maç öncesi piyasa kaydı yok"}
    else:
        x = _bul(ev, dep, ko, _liste())
        R = _burolar(x[0]) if x and x[1] == "1" else {}
        s = next((ad for w in SIRKET for ad in R if ad.lower().startswith(w)), None) or (max(R, key=lambda a: len(R[a])) if R else None)
        ms = [_p(v["ms"]) for v in R.values() if v.get("ms")]
        out = {"var": bool(R), "neden": "" if R else ("Büro oranı yok" if x else "Piyasada bu maç bulunamadı (en erken 1 gün önce)"),
               "sirket": s, "buro": len(R), "t": int(time.time()), "durum": "maç öncesi",
               "ms": {"p": round(median(ms) * 100, 1) if len(ms) >= EN_AZ_BURO else None, "n": len(ms),
                      "o1": (R[s].get("ms") or (None, None))[0], "o2": (R[s].get("ms") or (None, None))[1]} if R else None,
               "ah": _merdiven(R, "ah", s, 3, 2), "ou": _merdiven(R, "ou", s, 2, 3)}
        if R:
            try:
                os.makedirs(KAYIT, exist_ok=True)
                tmp = _dosya(mid) + f".{os.getpid()}.tmp"
                json.dump(out, open(tmp, "w"), ensure_ascii=False); os.replace(tmp, _dosya(mid))
            except Exception as e:
                print("[PİYASA] kayıt hata", repr(e)[:90])
    out["iddaa"] = _iddaa(ev, dep, ko) if ko else {}
    if len(_O) > 500:
        _O.clear()
    _O[mid] = (time.time(), out)
    return out
