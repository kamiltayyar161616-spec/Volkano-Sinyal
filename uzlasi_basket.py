"""29.12 (v3) Uzlaşı × iddaa — BASKETBOL, CANLI MAÇ TOPLAMI ALT/ÜST (kullanıcı: "basketbol tamamen alt üst odaklı"). SADECE KAYIT, bahis yok.
Her kaynağın GERÇEK çizgisi (Alt/Üst'ün tam %50 olduğu toplam, marjsız, çizgiler arası doğrusal; tek çizgide 1 sayı = %3.5) hesaplanır.
Kaynaklar (canlı, gecikmesiz): 1xBet LiveFeed (sports=3, toplam G17 T9/T10) · Volkano Betradar canlı (sportId=2, toplam pazarı 225/18)
29.12 v4: + Flashscore oran karşılaştırması (GB/DE/PL, ~15-20 büro: bet365, Betfair, William Hill, Ladbrokes, Unibet...; sadece AKTİF çizgiler) ·
  maç başına TEK sinyal · ≤3 büroda hepsi, fazlasında %80'i aynı yönde ≥1.5 sayı
Ayarlar (kullanıcıya söylendi, 29.12 onay "şimdi kuralım"; 29.12 ek: her büro iddaa'dan AYNI yöne ≥1.5 sayı, biri iddaa ile aynıysa sinyal yok): TUR 20 sn · iddaa dışında en az MIN_BURO=2 büro · uzlaşı = gerçek çizgilerin MEDYANI ·
  sinyal: |uzlaşı − iddaa gerçek çizgisi| ≥ ESIK_SAYI=3 → iddaa düşükse ÜST, yüksekse ALT (iddaa'nın ana çizgisinde) ·
  aynı maç + taraf bir kez · Volkano'nun aynı çizgideki oranı da kaydedilir · sonuç Volkano sonuç servisi (bri), başlamadan 3 sa sonra
  python3 uzlasi_basket.py tara · calis · rapor"""
import json, os, re, sqlite3, sys, time, traceback, unicodedata, urllib.request
from difflib import SequenceMatcher
from statistics import median
KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)

DB = os.path.join(KOK, "data", "iddaa_uzlasi_basket3.db")
SON = os.path.join(KOK, "data", "uzlasi_basket_son.json")
EVENTS = "https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true"
DETAY = "https://sportsbookv2.iddaa.com/sportsbook/event/{}"
XB = "https://1xbet.mobi/service-api/LiveFeed/Get1x2_VZip?sports=3&count=500&lng=en&mode=4&country=1&getEmpty=true&noFilterBlockEvent=true"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36", "Accept": "application/json, text/plain, */*"}
TUR_SN, MIN_BURO, ESIK_SAYI, EGIM, MIN_TEK, AYNI_YON = 20, 2, 3.0, 0.035, 1.5, 0.80   # MIN_TEK 29.12: her büro iddaa'dan aynı yöne en az 1.5 sayı
_STOP = {"bc", "bk", "kk", "sk", "bkk", "basket", "basketball", "club", "the", "de", "fc", "cb", "women", "w", "k", "u19", "u20", "u21", "ii"}
_VKFX = {"t": 0, "ed": {}}
FS_LIST = "https://global.flashscore.ninja/2/x/feed/f_3_0_3_en_1"
FS_ODDS = "https://global.ds.lsapp.eu/odds/pq_graphql?_hash=oce&eventId={}&projectId=2&geoIpCode={}&geoIpSubdivisionCode={}"
FS_H = {"User-Agent": "Mozilla/5.0", "x-fsign": "SW9D1eZo"}
FS_GEO = (("GB", "GBENG"), ("DE", "DEBE"), ("PL", "PL14"))          # 29.12: en çok büro bu üç ülkede (GB 16 toplam büro)
_FSC = {}


def log(*a):
    print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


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


def _kadin(s):
    s = f" {(s or '').lower()} "
    return "(k)" in s or "(w)" in s or "women" in s


def _bul(ev, dep, L):
    """L: [(ev, dep, veri)] -> en iyi eşleşen veri (iki takım da benzemeli, kadın/erkek aynı olmalı)"""
    en = None
    for e2, d2, x in L:
        # 29.12: kadın filtresi kaldırıldı — 1xBet kadın maçlarında takım adında (W) yazmıyor (ligde yazıyor)
        a, b = _benz(ev, e2), _benz(dep, d2)
        if min(a, b) >= 0.5 and (a + b) / 2 >= 0.65 and (en is None or a + b > en[0]):
            en = (a + b, x)
    return en[1] if en else None


def _nv(o1, o2):
    return (1 / o1) / (1 / o1 + 1 / o2)


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS s (iid INTEGER, taraf TEXT, t INTEGER, mac TEXT, lig TEXT, se INTEGER, sd INTEGER, cizgi REAL, idd REAL,
                 m_idd REAL, m_uz REAL, fark REAL, n INTEGER, kaynak TEXT, vk REAL, bri TEXT, ko INTEGER, h INTEGER, a INTEGER, PRIMARY KEY (iid, taraf))""")
    return c


def medyan(P):
    """[(çizgi, Üst oranı, Alt oranı)] -> gerçek çizgi (Alt/Üst %50)"""
    Q = sorted((L, (1 / u) / (1 / u + 1 / a)) for L, u, a in P if u and a and u > 1.01 and a > 1.01)
    if not Q:
        return None
    for (L1, p1), (L2, p2) in zip(Q, Q[1:]):
        if (p1 - 0.5) * (p2 - 0.5) <= 0 and p1 != p2 and L2 - L1 <= 6:
            return round(L1 + (p1 - 0.5) * (L2 - L1) / (p1 - p2), 1)
    L, p = min(Q, key=lambda x: abs(x[1] - 0.5))
    return round(L + (p - 0.5) / EGIM, 1)


# ---------- kaynaklar ----------
def kaynak_xb():
    try:
        with urllib.request.urlopen(urllib.request.Request(XB, headers=UA), timeout=20) as f:
            V = json.loads(f.read().decode("utf-8", "replace")).get("Value") or []
    except Exception as e:
        log("1xBet hata", repr(e)[:100]); return []
    out = []
    for g in V:
        if not g.get("O1") or not g.get("O2") or any(k in (g.get("L") or "") for k in ("Cyber", "eSports", "Esports", "NBA 2K", "Simulated", "Statistics", "3x3")):
            continue
        T = {}
        for o in (g.get("E") or []):
            if o.get("G") == 17 and o.get("T") in (9, 10) and o.get("C") and o.get("P") is not None:
                T.setdefault(float(o["P"]), {})[o["T"]] = o["C"]
        P = [(L, x[9], x[10]) for L, x in T.items() if 9 in x and 10 in x]
        if P:
            out.append((g["O1"], g["O2"], P))
    return out


def fs_canli():
    """Flashscore canlı basket listesi -> [(ev, dep, eventId)]"""
    try:
        with urllib.request.urlopen(urllib.request.Request(FS_LIST, headers=FS_H), timeout=15) as f:
            t = f.read().decode("utf-8", "replace")
    except Exception as e:
        log("Flashscore liste hata", repr(e)[:100]); return []
    out, x = [], {}
    for p in t.split("¬"):
        k, _, v = p.partition("÷")
        if k == "~AA":
            if x.get("AB") == "2" and x.get("AE") and x.get("AF"):
                out.append((x["AE"], x["AF"], x["id"]))
            x = {"id": v}
        elif k in ("AB", "AE", "AF"):
            x[k] = v
    if x.get("AB") == "2" and x.get("AE") and x.get("AF"):
        out.append((x["AE"], x["AF"], x["id"]))
    return out


def fs_tp(eid):
    """Flashscore oran karşılaştırması -> {büro adı: [(çizgi, Üst, Alt)]} (sadece AKTİF çizgiler; uzatmalı toplam öncelikli)"""
    if eid in _FSC and time.time() - _FSC[eid][0] < 15:
        return _FSC[eid][1]
    R = {}
    for geo, sub in FS_GEO:
        try:
            with urllib.request.urlopen(urllib.request.Request(FS_ODDS.format(eid, geo, sub), headers=FS_H), timeout=15) as f:
                d = json.loads(f.read().decode())["data"]["findOddsByEventId"]
        except Exception:
            continue
        B = {b["bookmaker"]["id"]: b["bookmaker"]["name"] for b in (d.get("settings") or {}).get("bookmakers") or []}
        for o in d.get("odds") or []:
            if o.get("bettingType") != "OVER_UNDER" or o.get("bettingScope") not in ("FULL_TIME_OVER_TIME", "FULL_TIME"):
                continue
            ad = B.get(o.get("bookmakerId")) or str(o.get("bookmakerId"))
            if ad.lower().startswith("1xbet"):
                continue                                              # 1xBet zaten kendi akışından
            T = {}
            for x in o.get("odds") or []:
                if not x.get("active"):
                    continue
                try:
                    L, od = float((x.get("handicap") or {}).get("value")), float(x.get("value"))
                except (TypeError, ValueError):
                    continue
                T.setdefault(L, {})[x.get("selection")] = od
            P = [(L, v["OVER"], v["UNDER"]) for L, v in T.items() if "OVER" in v and "UNDER" in v]
            if P and (ad not in R or o.get("bettingScope") == "FULL_TIME_OVER_TIME"):
                R[ad] = P
    _FSC[eid] = (time.time(), R)
    return R


def vk_tp(bri):
    """Volkano canlı basket toplam: Betradar no -> [(çizgi, Üst, Alt)] ya da None"""
    if not bri:
        return None
    try:
        import iyms_kars as IK
        v, _ = IK._vk_fx()
        if time.time() - _VKFX["t"] > 30:
            F = (v.get("Offer/GetFixtures", [("sportId", 2), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
            ed = {}
            for f in F:
                for x in f.get("v") or []:
                    if str(x.get("pn")).lower() == "betradar" and x.get("ed"):
                        ed[str(x["ed"])] = f
            _VKFX.update(t=time.time(), ed=ed)
        f = _VKFX["ed"].get(str(bri))
        if not f:
            return None
        d = v.get("Offer/GetEventMarkets", [("eventIds", f.get("ai")), ("dpId", v.DP_ID)])
        e = d[0] if isinstance(d, list) and d else (d or {})
        T = {}
        for pz in e.get("m", []) or []:
            if str(pz.get("id")) not in ("225", "18"):
                continue
            for b in pz.get("b", []) or []:
                n = str(b.get("n") or b.get("id") or "").strip().upper()
                try:
                    L, od = float(b.get("bl")), float(b.get("od"))
                except (TypeError, ValueError):
                    continue
                k = "U" if n.startswith(("OVER", "ÜST", "UST", "+")) else "A" if n.startswith(("UNDER", "ALT", "-")) else None
                if k:
                    T.setdefault(L, {})[k] = od
        P = [(L, x["U"], x["A"]) for L, x in T.items() if "U" in x and "A" in x]
        return P or None
    except Exception as e:
        log("Volkano hata", repr(e)[:100])
    return None


def iddaa():
    import ucuz_bot as U
    S = U.SI
    E = [e for e in (S.get(EVENTS, timeout=15).json().get("data", {}).get("events", []) or []) if e.get("il")]
    out = []
    for e in E:
        try:
            d = S.get(DETAY.format(e["i"]), timeout=10).json().get("data") or {}
        except Exception:
            continue
        sc = d.get("sc") or {}
        try:
            se, sd = int((sc.get("ht") or {}).get("c")), int((sc.get("at") or {}).get("c"))
        except (TypeError, ValueError):
            continue                                         # başlamamış
        P = []
        for m in d.get("m", []) or []:
            if m.get("st") != 140 or m.get("s") != 1:
                continue
            o = {str(x.get("n")).strip(): x.get("odd") for x in (m.get("o") or [])}
            try:
                P.append((float(str(m.get("sov")).replace(",", ".")), float(o["Üst"]), float(o["Alt"])))
            except (KeyError, TypeError, ValueError):
                continue
        P = [x for x in P if x[1] > 1.01 and x[2] > 1.01]
        out.append({"iid": e["i"], "ev": e.get("hn") or "", "dep": e.get("an") or "", "lig": str(e.get("ci") or ""), "se": se, "sd": sd, "tp": P,
                    "bri": str(e.get("bri") or ""), "ko": int(float(e.get("d") or 0) / (1000 if float(e.get("d") or 0) > 1e12 else 1))})
    return out


def tur(c=None):
    I = iddaa()
    XBL = kaynak_xb()
    FSL = fs_canli()
    n_tp = n_uz = n_sin = 0
    for x in I:
        mac = f"{x['ev']} - {x['dep']}"
        xb = _bul(x["ev"], x["dep"], XBL)
        vk = vk_tp(x["bri"])
        M, K = [], []
        fe = _bul(x["ev"], x["dep"], FSL)
        FS = fs_tp(fe) if fe else {}
        for ad_, P in [("1xBet", xb), ("Volkano", vk)] + sorted(FS.items()):
            m = medyan(P) if P else None
            if m is not None:
                M.append(m); K.append(f"{ad_} {m}")
        mi = medyan(x["tp"]) if x["tp"] else None
        if c is None:
            print(f"  {mac} {x['se']}-{x['sd']} · iddaa gerçek çizgi {mi} ({len(x['tp'])} çizgi) · {len(K)} büro {K[:6] if K else 'büro yok'} · Flashscore {'var' if fe else 'yok'} · 1xBet {'var' if xb else 'yok'} · Volkano {'var' if vk else 'yok (bri ' + x['bri'] + ')'}")
        if mi is None:
            continue
        n_tp += 1
        if len(M) < MIN_BURO:
            continue
        n_uz += 1
        mu = median(M)
        fark = round(mu - mi, 1)
        if c is None:
            print(f"     uzlaşı {mu} · iddaa {mi} · fark {fark:+}")
            continue
        if abs(fark) < ESIK_SAYI:
            continue
        ayni = sum(1 for m in M if (m - mi) * (1 if fark > 0 else -1) >= MIN_TEK)
        if ayni < (len(M) if len(M) <= 3 else AYNI_YON * len(M)):       # 29.12: ≤3 büroda HEPSİ, fazlasında %80'i aynı yönde ≥1.5 sayı
            continue
        taraf = "Üst" if fark > 0 else "Alt"
        L, u, a = min(x["tp"], key=lambda z: abs(z[1] - z[2]))           # iddaa ana çizgi
        o = u if taraf == "Üst" else a
        v = None
        for L2, u2, a2 in (vk or []):
            if L2 == L:
                v = u2 if taraf == "Üst" else a2
        if c.execute("SELECT 1 FROM s WHERE iid=?", (x["iid"],)).fetchone():
            continue                                                     # 29.12: maç başına TEK sinyal (ilk gelen)
        cur = c.execute("INSERT OR IGNORE INTO s (iid, taraf, t, mac, lig, se, sd, cizgi, idd, m_idd, m_uz, fark, n, kaynak, vk, bri, ko) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (x["iid"], taraf, int(time.time()), mac, x["lig"], x["se"], x["sd"], L, o, mi, mu, fark, len(M), ", ".join(K)[:900], v, x["bri"], x["ko"]))
        if cur.rowcount:
            n_sin += 1
            log("SİNYAL", mac, f"{x['se']}-{x['sd']}", f"{L:g} {taraf}", f"@{o}", f"Volkano {v}", f"iddaa çizgi {mi} · uzlaşı {mu} ({fark:+}) · {len(M)} büro, {ayni} aynı yönde")
    if c is not None:
        c.commit()
        try:
            json.dump({"t": int(time.time()), "iddaa": len(I), "tp": n_tp, "uz": n_uz, "xb": len(XBL), "vk": len(_VKFX["ed"])}, open(SON + ".tmp", "w"))
            os.replace(SON + ".tmp", SON)
        except Exception:
            pass
    log(f"iddaa canlı {len(I)} · toplam açık {n_tp} · uzlaşılı {n_uz} · 1xBet {len(XBL)} · Flashscore canlı {len(FSL)} · Volkano canlı fikstür {len(_VKFX['ed'])} · yeni sinyal {n_sin}")


def sonuclandir(c):
    for bri, ko in c.execute("SELECT DISTINCT bri, ko FROM s WHERE h IS NULL AND bri<>'' AND ko < ?", (time.time() - 3 * 3600,)).fetchall():
        try:
            r = urllib.request.Request(f"https://sportfeedresultsapi.xtreme.bet/api/public/Results/Sport/sr:match:{bri}", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(r, timeout=15) as f:
                P = (json.loads(f.read().decode("utf-8")) or {}).get("periods") or []
            ft = next(((int(x["homeScore"]), int(x["awayScore"])) for x in P if x.get("type") == 100), None)
            if ft:
                c.execute("UPDATE s SET h=?, a=? WHERE bri=?", (ft[0], ft[1], bri))
        except Exception:
            pass
    c.commit()


def rapor():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    R = c.execute("SELECT taraf, cizgi, idd, fark, h, a, vk FROM s").fetchall()
    B = [r for r in R if r[4] is not None and r[4] + r[5] != r[1]]
    print(f"sinyal {len(R)} · biten {len(B)}")
    k = lambda r: (r[4] + r[5] > r[1]) if r[0] == "Üst" else (r[4] + r[5] < r[1])
    for ad, f in (("Hepsi", lambda r: True), ("Üst", lambda r: r[0] == "Üst"), ("Alt", lambda r: r[0] == "Alt"),
                  ("Fark 3-5", lambda r: abs(r[3]) < 5), ("Fark 5+", lambda r: abs(r[3]) >= 5)):
        X = [r for r in B if f(r)]
        if X:
            w = sum(k(r) for r in X)
            roi = sum((r[2] - 1) if k(r) else -1 for r in X)
            V = [r for r in X if r[6]]
            vroi = sum(((r[6] - 1) if k(r) else -1) for r in V)
            print(f"  {ad:10} {len(X):4} · tuttu %{100*w/len(X):.0f} · iddaa ROI {100*roi/len(X):+.1f}%" + (f" · Volkano ({len(V)}) ROI {100*vroi/len(V):+.1f}%" if V else ""))


def _kazandi(r):
    return (r["h"] + r["a"] > r["cizgi"]) if r["taraf"] == "Üst" else (r["h"] + r["a"] < r["cizgi"])


GORUNUR_FARK = 5      # 29.12 kullanıcı onayı: Canlı/Bitenler listesinde sadece |fark| ≥ 5 sayı; karne tüm grupları gösterir


def sayfa():
    """SAHA sekmesi verisi"""
    d = {"G": [], "B": [], "karne": [], "yas": None, "iddaa": 0, "uz": 0, "xb": 0, "vk": 0}
    try:
        j = json.load(open(SON)); d.update(iddaa=j["iddaa"], uz=j["uz"], xb=j["xb"], vk=j["vk"], yas=int(time.time() - j["t"]))
    except Exception:
        pass
    if not os.path.exists(DB):
        return d
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True); c.row_factory = sqlite3.Row
    saat = lambda t: time.strftime("%d.%m %H:%M", time.gmtime(t + 3 * 3600))
    for r in c.execute("SELECT * FROM s WHERE h IS NULL AND t > ? ORDER BY t DESC", (time.time() - 5 * 3600,)):
        if abs(r["fark"]) >= GORUNUR_FARK:                     # 29.12 kullanıcı: sekmede sadece fark 5+ (kayıt hepsini tutar)
            d["G"].append(dict(r, saat=saat(r["t"])))
    B = [dict(r) for r in c.execute("SELECT * FROM s WHERE h IS NOT NULL ORDER BY t DESC")]
    B = [r for r in B if r["h"] + r["a"] != r["cizgi"]]
    for r in [x for x in B if abs(x["fark"]) >= GORUNUR_FARK][:80]:
        d["B"].append(dict(r, saat=saat(r["t"]), ok=_kazandi(r), son=f"{r['h']}-{r['a']} ({r['h'] + r['a']})"))
    for ad, f in (("Hepsi", lambda r: True), ("Üst", lambda r: r["taraf"] == "Üst"), ("Alt", lambda r: r["taraf"] == "Alt"),
                  ("Fark 3-5 sayı", lambda r: abs(r["fark"]) < 5), ("Fark 5+ sayı", lambda r: abs(r["fark"]) >= 5)):
        X = [r for r in B if f(r)]
        if X:
            w = sum(_kazandi(r) for r in X); net = sum((r["idd"] - 1) if _kazandi(r) else -1 for r in X)
            V = [r for r in X if r["vk"]]; vn = sum((r["vk"] - 1) if _kazandi(r) else -1 for r in V)
            d["karne"].append({"ad": ad, "n": len(X), "w": w, "yuz": round(100 * w / len(X)), "roi": round(100 * net / len(X), 1),
                               "vn": len(V), "vroi": round(100 * vn / len(V), 1) if V else None})
    return d


def calis():
    c = db(); son = 0
    log("başladı", f"· ALT/ÜST · tur {TUR_SN} sn · en az {MIN_BURO} büro · eşik {ESIK_SAYI:g} sayı")
    while True:
        t0 = time.time()
        try:
            tur(c)
            if time.time() - son > 900:
                son = time.time(); sonuclandir(c)
        except Exception:
            traceback.print_exc()
        time.sleep(max(5, TUR_SN - (time.time() - t0)))


if __name__ == "__main__":
    {"tara": lambda: tur(None), "calis": calis, "rapor": rapor}[sys.argv[1] if len(sys.argv) > 1 else "tara"]()
