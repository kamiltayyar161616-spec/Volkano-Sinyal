"""29.12 (v2) Uzlaşı × iddaa — BASKETBOL, CANLI MAÇ SONUCU (2 yollu). SADECE KAYIT, bahis yok.
NowGoal ve 7M'nin basket oranları canlıda güncellenmiyor (28.12 ölçüldü) → kaynaklar doğrudan büroların CANLI akışları:
  1xBet   : LiveFeed Get1x2_VZip?sports=3 (liste içinde ana oranlar, maç başına istek yok)
  Volkano : Betradar canlı fikstür (sportId=2) -> 2 seçenekli '1'/'2' pazarı
  7M      : comlive_{3,4,8,9}.js — SADECE son TAZE_7M sn'de güncellenmiş büro oranları
Ayarlar (kullanıcıya bildirildi; 10 bağımsız canlı büro ücretsiz kaynaklarda yok):
  TUR 20 sn · en az MIN_BURO=3 kaynak · uzlaşı = marjsız ev ihtimallerinin MEDYANI · 7M oranı en fazla 180 sn eski ·
  iddaa'nın 1.01 ve altı (kapalı) oranları yok sayılır · sinyal: iddaa marjsız ihtimali uzlaşının en az %10 üstü ·
  aynı maç + seçenek bir kez · Volkano'nun o anki oranı da kaydedilir · sonuç Volkano sonuç servisinden (bri), başlamadan 3 sa sonra
  python3 uzlasi_basket.py tara   (kayıt yok; kaynak başına eşleşme ve oranları yazar)
  python3 uzlasi_basket.py calis · rapor"""
import json, os, re, sqlite3, sys, time, traceback, unicodedata, urllib.request
from difflib import SequenceMatcher
from statistics import median
KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)

DB = os.path.join(KOK, "data", "iddaa_uzlasi_basket2.db")
EVENTS = "https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true"
DETAY = "https://sportsbookv2.iddaa.com/sportsbook/event/{}"
XB = "https://1xbet.mobi/service-api/LiveFeed/Get1x2_VZip?sports=3&count=500&lng=en&mode=4&country=1&getEmpty=true&noFilterBlockEvent=true"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36", "Accept": "application/json, text/plain, */*"}
TUR_SN, MIN_BURO, ESIK, TAZE_7M = 20, 3, 0.10, 180
_STOP = {"bc", "bk", "kk", "sk", "bkk", "basket", "basketball", "club", "the", "de", "fc", "cb", "women", "w", "k", "u19", "u20", "u21", "ii"}
_VKFX = {"t": 0, "ed": {}}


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
    c.execute("""CREATE TABLE IF NOT EXISTS s (iid INTEGER, sec TEXT, t INTEGER, mac TEXT, lig TEXT, se INTEGER, sd INTEGER, idd REAL,
                 p_idd REAL, p_uz REAL, fark REAL, n INTEGER, kaynak TEXT, vk REAL, bri TEXT, ko INTEGER, h INTEGER, a INTEGER, PRIMARY KEY (iid, sec))""")
    return c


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
        E = {(o.get("G"), o.get("T")): o.get("C") for o in (g.get("E") or []) if o.get("C")}
        ms = None
        if E.get((101, 401)) and E.get((101, 402)):            # kazanan (uzatma dahil)
            ms = (E[(101, 401)], E[(101, 402)])
        elif E.get((1, 1)) and E.get((1, 3)) and not E.get((1, 2)):
            ms = (E[(1, 1)], E[(1, 3)])
        if ms:
            out.append((g["O1"], g["O2"], ms))
    return out


def kaynak_7m():
    try:
        import b7m
        O = b7m.oranlar()
    except Exception as e:
        log("7M hata", repr(e)[:100]); return []
    out = []
    for mid, v in O.items():
        taze = [x["MS"] for x in v.values() if "MS" in x and x["MS"][2] <= TAZE_7M]
        if not taze:
            continue
        a = b7m.ad(mid)
        if a:
            out.append((a[0], a[1], [(t[0], t[1]) for t in taze]))
    return out


def vk_ms(bri):
    """Volkano canlı basket: Betradar no -> 2 seçenekli 1/2 pazarının oranları (ev, dep) ya da None"""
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
        for pz in e.get("m", []) or []:
            B = {str(b.get("n")).strip().upper(): b for b in pz.get("b", []) or [] if b.get("bl") in (None, "", 0)}
            if set(B) == {"1", "2"}:
                o1, o2 = float(B["1"].get("od") or 0), float(B["2"].get("od") or 0)
                if o1 > 1.01 and o2 > 1.01:
                    return (o1, o2)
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
        ms = None
        for m in d.get("m", []) or []:
            o = {str(x.get("n")).strip(): x.get("odd") for x in (m.get("o") or [])}
            if m.get("s") == 1 and set(o) == {"1", "2"} and not m.get("sov"):
                try:
                    a, b = float(o["1"]), float(o["2"])
                except (TypeError, ValueError):
                    continue
                if a > 1.01 and b > 1.01:
                    ms = (a, b); break
        out.append({"iid": e["i"], "ev": e.get("hn") or "", "dep": e.get("an") or "", "lig": str(e.get("ci") or ""), "se": se, "sd": sd, "ms": ms,
                    "bri": str(e.get("bri") or ""), "ko": int(float(e.get("d") or 0) / (1000 if float(e.get("d") or 0) > 1e12 else 1))})
    return out


def tur(c=None):
    I = iddaa()
    XBL, M7 = kaynak_xb(), kaynak_7m()
    n_ms = n_uz = n_sin = 0
    for x in I:
        mac = f"{x['ev']} - {x['dep']}"
        xb = _bul(x["ev"], x["dep"], XBL)
        m7 = _bul(x["ev"], x["dep"], M7)
        vk = vk_ms(x["bri"])
        P, K = [], []
        if xb:
            P.append(_nv(*xb)); K.append("1xBet")
        for o in (m7 or []):
            P.append(_nv(*o)); K.append("7M")
        if vk:
            P.append(_nv(*vk)); K.append("Volkano")
        if c is None:
            print(f"  {mac} {x['se']}-{x['sd']} · iddaa {x['ms']} · kaynak {len(P)} {K} · 1xBet {xb} · Volkano {vk} · 7M {m7}")
        if not x["ms"]:
            continue
        n_ms += 1
        if len(P) < MIN_BURO:
            continue
        n_uz += 1
        pu, pi = median(P), _nv(*x["ms"])
        for sec, p_i, p_u, o, v in (("1", pi, pu, x["ms"][0], vk[0] if vk else None), ("2", 1 - pi, 1 - pu, x["ms"][1], vk[1] if vk else None)):
            fark = p_i / p_u - 1 if p_u > 0 else 0
            if c is None:
                print(f"     {sec}: iddaa %{100*p_i:.0f} uzlaşı %{100*p_u:.0f} fark {100*fark:+.0f}%")
            elif fark >= ESIK:
                cur = c.execute("INSERT OR IGNORE INTO s (iid, sec, t, mac, lig, se, sd, idd, p_idd, p_uz, fark, n, kaynak, vk, bri, ko) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                (x["iid"], sec, int(time.time()), mac, x["lig"], x["se"], x["sd"], o, round(p_i, 4), round(p_u, 4), round(fark, 4), len(P),
                                 ",".join(K), v, x["bri"], x["ko"]))
                if cur.rowcount:
                    n_sin += 1
                    log("SİNYAL", mac, f"{x['se']}-{x['sd']}", sec, f"@{o}", f"Volkano {v}", f"iddaa %{100*p_i:.0f} uzlaşı %{100*p_u:.0f} (+%{100*fark:.0f}, {len(P)} kaynak)")
    if c is not None:
        c.commit()
    log(f"iddaa canlı {len(I)} · MS açık {n_ms} · uzlaşılı {n_uz} · 1xBet {len(XBL)} · 7M taze {len(M7)} · Volkano canlı fikstür {len(_VKFX['ed'])} · yeni sinyal {n_sin}")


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
    R = c.execute("SELECT sec, idd, p_uz, fark, h, a, vk FROM s").fetchall()
    B = [r for r in R if r[4] is not None]
    print(f"sinyal {len(R)} · biten {len(B)}")
    k = lambda r: (r[4] > r[5]) if r[0] == "1" else (r[5] > r[4])
    for ad, f in (("Hepsi", lambda r: True), ("Fark %10-20", lambda r: r[3] < .2), ("Fark %20+", lambda r: r[3] >= .2)):
        X = [r for r in B if f(r)]
        if X:
            w = sum(k(r) for r in X)
            roi = sum((r[1] - 1) if k(r) else -1 for r in X)
            V = [r for r in X if r[6]]
            vroi = sum(((r[6] - 1) if k(r) else -1) for r in V)
            print(f"  {ad:12} {len(X):4} · tuttu %{100*w/len(X):.0f} (uzlaşı bekl. %{100*sum(r[2] for r in X)/len(X):.0f}) · iddaa ROI {100*roi/len(X):+.1f}%"
                  + (f" · Volkano ({len(V)}) ROI {100*vroi/len(V):+.1f}%" if V else ""))


def calis():
    c = db(); son = 0
    log("başladı", f"· tur {TUR_SN} sn · en az {MIN_BURO} kaynak · eşik %{100*ESIK:.0f} · 7M ≤{TAZE_7M} sn")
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
