"""
BasketOracle veri katmanı — NowGoal (maç + takım geçmişi) + 1xBet (oranlar).
AllSports API'nin yerine geçer; app.py'nin kullandığı fonksiyonlar ve çıktı alanları aynıdır:
  get_fixtures_by_date(date) · get_match_data(home_id, away_id, league_key) · get_odds(match_id)
  _league_cache · _odds_cache · get_team_matches_from_league (debug uyumu)

NowGoal (robots.txt'nin izin verdiği yollar):
  /basketball/match/sitemap.xml     -> günün maç numaraları
  /basketball/analysis/<id>         -> maç bilgisi (takımlar, lig, saat, durum, skor), iki takımın son 20 maçı
                                       (skor, İY, çeyrekler), piyasa handikap / toplam çizgisi
1xBet (1xbet.mobi LineFeed, SAHA xbet.py ile aynı yol): basketbol (sport=3) bülten + maç detayı
  G101 T401/T402 = maç sonucu (uzatmalar dahil) · G2 T7/T8 = handikap · G17 T9/T10 = alt/üst
  '1 half' alt oyunu G17 = İY alt/üst
match_id = league_key = NowGoal maç numarası (analiz sayfası bununla açılır).
"""

import datetime
import json
import os
import re
import threading
import time
import urllib.request
from difflib import SequenceMatcher

TZ_OFFSET = int(os.environ.get("BASKET_TZ", "3"))      # gösterim + gün sınırı: Türkiye saati
SITES = ["https://www.nowgoal.net", "https://www.nowgoal.world"]
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
XB = "https://1xbet.mobi/service-api/LineFeed"
XH = dict(UA, Accept="application/json, text/plain, */*")
KLASOR = os.environ.get("BASKET_CACHE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ng_cache"))
NG_TZ = float(os.environ.get("NG_TZ", "8"))          # NowGoal sayfa saati (GMT+8; test bunu doğrular)
GMT8 = datetime.timezone(datetime.timedelta(hours=NG_TZ))

EXCLUDE_KW = [
    "women", "woman", "feminin", "ladies", "wnba", "wnbl",
    "u16", "u17", "u18", "u19", "u20", "u21", "u22", "u23",
    "youth", "junior", "reserve", "academy",
    "3x3", "beach", "streetball", "friendly", "exhibition", "2k",
]

_league_cache = {}       # uyum için (eski debug endpoint'i temizliyor)
_odds_cache = {}         # match_id -> (zaman, oranlar)
_A = {}                  # match_id -> analiz (bellek)
_SM = {"t": 0, "ids": []}
_XB = {"t": 0, "E": []}
_GL = {"t": 0, "M": {}}   # Goaloo canlı liste (us.xml): maç no -> gerçek saat/durum/skor
GL_URL = "https://live.goaloo.live/gf/nba/us.xml"
_kilit = threading.Lock()
_isci = {"calisiyor": False}


# ───────────────────────────── HTTP
def _ng(path):
    son = None
    for site in SITES:
        try:
            req = urllib.request.Request(site + path, headers=dict(UA, Referer=site + "/"))
            with urllib.request.urlopen(req, timeout=25) as r:
                b = r.read().decode("utf-8", errors="replace")
            if "Page Not Found" in b[:30000] and "_matchInfo" not in b:
                son = ValueError("bulunamadı"); continue
            return b
        except Exception as e:
            son = e
    raise son


def _xb(path):
    with urllib.request.urlopen(urllib.request.Request(XB + path, headers=XH), timeout=40) as f:
        return json.loads(f.read().decode("utf-8", "replace"))


# ───────────────────────────── NowGoal analiz sayfası
def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _tablo(s, tid):
    """table_v1 / table_v2: [{t, home_id, away_id, h, a, ht_h, ht_a, q[8], total_line}] (yeni -> eski)"""
    i = s.find(f'id="{tid}"')
    if i < 0:
        return []
    seg = s[i:s.find("</table>", i)]
    out = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", seg, re.S):
        nm = re.search(r'name="([\d,]+)"', r)
        ids = re.findall(r"team/summary/(\d+)", r)
        if not nm or len(ids) < 2:
            continue
        v = [int(x) for x in nm.group(1).split(",") if x != ""]
        if len(v) < 2:
            continue
        t = re.search(r"data-t='([^']+)'", r)
        ht = re.search(r"</td>\s*<td>(\d+)-(\d+)</td>", r)
        tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        tl = None
        if len(tds) >= 12:
            try:
                tl = float(re.sub(r"<[^>]+>", "", tds[11]).strip())
            except ValueError:
                tl = None
        q = v[2:10] if len(v) >= 10 else [None] * 8
        out.append({"t": t.group(1) if t else "", "home_id": int(ids[0]), "away_id": int(ids[1]), "h": v[0], "a": v[1],
                    "ht_h": int(ht.group(1)) if ht else (q[0] + q[2] if q[0] is not None else None),
                    "ht_a": int(ht.group(2)) if ht else (q[1] + q[3] if q[1] is not None else None),
                    "q": q, "total_line": tl})
    return out


def _cizgi(x):
    return None if x is None or abs(x) >= 900 else x          # NowGoal 999 = çizgi yok


def _ters(x):
    return None if x is None else -x                          # NowGoal AH işareti 1xBet'in tersi -> ev sahibi handikabı yapılır


def _analiz_parse(s, mid):
    def js(pat, cast=str):
        m = re.search(pat, s)
        return cast(m.group(1)) if m else None
    mi = s[s.find("var _matchInfo"):][:800]
    def mv(k, q=True):
        m = re.search(rf"{k}:\s*'([^']*)'" if q else rf"{k}:\s*(-?\d+)", mi)
        return m.group(1) if m else None
    tstr = re.search(r"time:\s*ToLocalTime\('([^']+)'\)", mi)
    ko = None
    if tstr:
        try:
            ko = datetime.datetime.strptime(tstr.group(1), "%m/%d/%Y %I:%M:%S %p").replace(tzinfo=GMT8).astimezone(datetime.timezone.utc)
        except ValueError:
            ko = None
    st = _int(mv("state", False))
    h = a = hh = ha = None
    i = s.find('id="mScore"')
    if i >= 0:
        seg = s[i:i + 1500]
        p = re.findall(r'class="score"[^>]*>(\d+)<', seg)
        if len(p) == 2:
            h, a = int(p[0]), int(p[1])
        hs = re.search(r"\((\d+)-(\d+),(\d+)-(\d+)\)", seg)
        if hs:
            hh, ha = int(hs.group(1)), int(hs.group(2))
    return {"mid": str(mid), "home": mv("hName"), "away": mv("gName"), "lig": mv("lName"),
            "home_id": _int(mv("hId", False)), "away_id": _int(mv("gId", False)), "state": st,
            "ko": ko.isoformat() if ko else None, "h": h, "a": a, "ht_h": hh, "ht_a": ha,
            "ah_line": _ters(_cizgi(js(r"var _AHGoal\s*=\s*(-?[\d.]+)", float))), "ou_line": _cizgi(js(r"var _OUGoal\s*=\s*([\d.]+)", float)),
            "v1": _tablo(s, "table_v1"), "v2": _tablo(s, "table_v2"), "at": time.time()}


def _dosya(mid):
    return os.path.join(KLASOR, f"{mid}.json")


def _yas(an):
    """bu analiz ne kadar taze tutulmalı (sn)"""
    if an.get("state") == -1:
        return 10 ** 9                                   # bitti: bir daha çekme
    ko = datetime.datetime.fromtimestamp(an["ko_x"], datetime.timezone.utc) if an.get("ko_x") else \
        (datetime.datetime.fromisoformat(an["ko"]) if an.get("ko") else None)
    if ko:
        kalan = (ko - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
        if kalan > 3 * 3600:
            return 3 * 3600
        if kalan > -4 * 3600:
            return 600                                   # başlamak üzere / canlı
    return 3600


def analiz(mid, zorla=False):
    mid = str(mid)
    an = _A.get(mid)
    if an is None and os.path.exists(_dosya(mid)):
        try:
            an = json.load(open(_dosya(mid)))
            _A[mid] = an
        except Exception:
            an = None
    if an and not zorla and time.time() - an.get("at", 0) < _yas(an):
        return an
    try:
        yeni = _analiz_parse(_ng(f"/basketball/analysis/{mid}"), mid)
    except Exception as e:
        print(f"[NG] analiz {mid} alınamadı: {e}")
        return an
    if not yeni.get("home"):
        return an
    for k in ("ko_x", "xb", "q"):                             # 1xBet saati ve son maç öncesi oranlar kalıcı
        if an and an.get(k):
            yeni[k] = an[k]
    _A[mid] = yeni
    _yaz(yeni)
    return yeni


def _yaz(an):
    try:
        os.makedirs(KLASOR, exist_ok=True)
        tmp = _dosya(an["mid"]) + f".{os.getpid()}.tmp"
        json.dump(an, open(tmp, "w"), ensure_ascii=False)
        os.replace(tmp, _dosya(an["mid"]))
    except Exception:
        pass


def _diskten(mid):
    an = _A.get(mid)
    f = _dosya(mid)
    try:
        if os.path.exists(f) and (an is None or os.path.getmtime(f) > an.get("at", 0) + 1):
            an = json.load(open(f))
            _A[mid] = an
    except Exception:
        pass
    return an


def _sitemap():
    if time.time() - _SM["t"] < 1800 and _SM["ids"]:
        return _SM["ids"]
    try:
        b = _ng("/basketball/match/sitemap.xml")
        ids = list(dict.fromkeys(re.findall(r"/basketball/match/analysis/(\d+)", b) + re.findall(r"/basketball/analysis/(\d+)", b)))
        if ids:
            _SM.update(t=time.time(), ids=ids)
    except Exception as e:
        print(f"[NG] sitemap alınamadı: {e}")
    return _SM["ids"]


def _gl_liste():
    """Goaloo basketbol canlı listesi (futboldaki bf_us.js'in basket karşılığı): dünün+bugünün+yarının maçları,
    gerçek başlama saati (UTC), durum, skor, çeyrekler. Maç no = NowGoal analiz no. 60 sn önbellek."""
    if time.time() - _GL["t"] < 60 and _GL["M"]:
        return _GL["M"]
    try:
        req = urllib.request.Request(GL_URL, headers=dict(UA, Referer="https://live.goaloo.live/basketball"))
        with urllib.request.urlopen(req, timeout=15) as f:
            b = f.read().decode("utf-8", "replace")
        M = {}
        for satir in re.findall(r"<h><!\[CDATA\[(.*?)\]\]></h>", b, re.S):
            x = satir.split("^")
            if len(x) < 21 or not x[0].isdigit():
                continue
            t = [int(v) for v in re.findall(r"\d+", x[4])]
            if len(t) < 6:
                continue
            ko = datetime.datetime(t[0], t[1], t[3], t[4], t[5], tzinfo=datetime.timezone.utc).timestamp()  # "2026,12-1,06,20,30,00" (JS ayı)
            q = [_int(v) for v in x[13:21]]
            M[x[0]] = {"ko_x": ko, "state": _int(x[5]), "saat": x[6], "lig": x[1],
                       "home": re.sub(r"\[[^\]]*\]$", "", x[8]).strip(), "away": re.sub(r"\[[^\]]*\]$", "", x[10]).strip(),
                       "home_id": _int(x[7]), "away_id": _int(x[9]), "h": _int(x[11]), "a": _int(x[12]), "q": q,
                       "ht_h": q[0] + q[2] if q[0] is not None and q[2] is not None else None,
                       "ht_a": q[1] + q[3] if q[1] is not None and q[3] is not None else None}
        if M:
            _GL.update(t=time.time(), M=M)
    except Exception as e:
        print(f"[GL] liste alınamadı: {e}")
    return _GL["M"]


def _gl_uygula(an, g):
    """Goaloo kaydını analize işle (değiştiyse diske yaz: maç listeden düşünce de kalsın)"""
    d = False
    for k in ("ko_x", "state", "h", "a", "ht_h", "ht_a", "q"):
        if g.get(k) is not None and an.get(k) != g[k]:
            an[k] = g[k]
            d = True
    if d:
        _yaz(an)
    return an


def _haric(*adlar):
    t = " ".join(a or "" for a in adlar).lower()
    return any(k in t for k in EXCLUDE_KW) or bool(re.search(r"\(w\)|\bw$| women", t))


def _isci_dongu():
    """arka plan: sitemap'teki maçların analizini sırayla tazeler. Tek işçi çalışır (dosya kilidi);
    diğer gunicorn işçisi aynı disk önbelleğini okur. Sitemap sonu (bugün/yarın) önce."""
    import fcntl
    os.makedirs(KLASOR, exist_ok=True)
    kf = open(os.path.join(KLASOR, ".isci.lock"), "w")
    try:
        fcntl.flock(kf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        while True:                                      # başka işçi çalışıyor: sadece bülteni tazele (saat eşleşmesi için)
            try:
                _xb_bulten()
            except Exception:
                pass
            time.sleep(600)
    while True:
        try:
            _xb_bulten()
            G = _gl_liste()
            once = sorted((m for m, g in G.items() if g["state"] in (0, None) or (g["state"] or 0) > 0), key=lambda m: G[m]["ko_x"])
            for mid in once + [m for m in G if m not in once] + list(reversed(_sitemap())):
                an = _A.get(mid)
                if an is None or time.time() - an.get("at", 0) >= _yas(an):
                    analiz(mid)
                    time.sleep(0.6)
            _oran_on_yukle()
        except Exception as e:
            print(f"[NG] işçi hatası: {e}")
        time.sleep(120)


def _oran_on_yukle(limit=40):
    """başlamak üzere olan maçların 1xBet oranlarını önceden çek ve analiz dosyasına yaz
    (bülten sadece maç öncesi: maç başlayınca/bitince kartta son maç öncesi oranlar kalır)"""
    simdi, n = time.time(), 0
    for mid in list(_A):
        an = _A.get(mid) or {}
        ko = an.get("ko_x")
        if not ko or an.get("state") not in (None, 0) or not (-600 < ko - simdi < 4 * 3600):
            continue
        if simdi - (an.get("xb") or {}).get("t", 0) < 1800:
            continue
        get_odds(mid)
        n += 1
        if n >= limit:
            break
        time.sleep(0.5)


def _isci_baslat():
    with _kilit:
        if not _isci["calisiyor"]:
            _isci["calisiyor"] = True
            threading.Thread(target=_isci_dongu, daemon=True).start()


# ───────────────────────────── FİKSTÜR
def _durum(an):
    st = an.get("state")
    if st == -1:
        return "finished"
    if st is not None and st < -1:
        return "postponed"
    if st is not None and st > 0:
        return "live"
    return "upcoming"


def get_fixtures_by_date(date_str):
    _isci_baslat()
    out = []
    G = _gl_liste()
    for mid in list(dict.fromkeys(list(G) + _sitemap())):
        an = _diskten(mid)                               # işçinin yazdığı en güncel kopya (ağa çıkmaz)
        gk = G.get(mid)
        if gk:
            if an and an.get("home_id"):
                an = _gl_uygula(an, gk)
            else:                                        # henüz analiz edilmedi: listede Goaloo bilgisiyle görünsün
                an = dict(gk, mid=mid, ko=datetime.datetime.fromtimestamp(gk["ko_x"], datetime.timezone.utc).isoformat())
        if not an or not an.get("ko") or not an.get("home_id"):
            continue
        if an.get("state") in (-4, -5, -14):            # iptal / ertelendi
            continue
        ko = datetime.datetime.fromisoformat(an["ko"])
        g = None
        if not an.get("ko_x") and _XB["E"] and an.get("state") != -1:
            g = _xb_esle(an, _XB["E"])
            if g:
                an["ko_x"] = g["S"]                      # gerçek saat kalıcı olsun (maç bitince 1xBet bülteninden düşer)
                _yaz(an)
        if an.get("ko_x"):
            g = True
            ko = datetime.datetime.fromtimestamp(an["ko_x"], datetime.timezone.utc)
        yerel = ko + datetime.timedelta(hours=TZ_OFFSET)
        if yerel.strftime("%Y-%m-%d") != date_str or _haric(an.get("lig"), an.get("home"), an.get("away")):
            continue
        st = _durum(an)
        xb = an.get("xb") or {}
        q = an.get("q") or [None] * 8
        canli = ""
        if st == "live":
            s = an.get("state")
            canli = "Devre" if s == 50 else (f"Q{s} {gk.get('saat') or ''}".strip() if gk and 1 <= s <= 4 else
                                              ("UZ" if s and s > 4 and s != 50 else "CANLI"))
        out.append({
            "match_id": mid, "home_team": an["home"], "away_team": an["away"],
            "home_id": an["home_id"], "away_id": an["away_id"],
            "league": an.get("lig") or "", "league_name": an.get("lig") or "", "league_key": int(mid),
            "time": yerel.strftime("%H:%M") if g or an.get("state") == -1 else "--:--", "timestamp": int(ko.timestamp()),
            "status": st, "live_min": canli,
            "home_score": an.get("h"), "away_score": an.get("a"),
            "home_ht_score": an.get("ht_h"), "away_ht_score": an.get("ht_a"),
            "quarters": dict(zip(("q1_home", "q1_away", "q2_home", "q2_away", "q3_home", "q3_away", "q4_home", "q4_away"), q)),
            "odd_home": xb.get("odd_home"), "odd_draw": None, "odd_away": xb.get("odd_away"),
            "ah_main_line": xb.get("ah_line"), "ah_main_home": xb.get("ah_home"), "ah_main_away": xb.get("ah_away"),
            "ou_lines_market": xb.get("ou_lines_market") or [], "iy_ou_lines_market": xb.get("iy_ou_lines_market") or [],
            "ng_ah_line": an.get("ah_line"), "ng_ou_line": an.get("ou_line"),
        })
    out.sort(key=lambda x: x["timestamp"])
    return out


# ───────────────────────────── TAKIM GEÇMİŞİ
def _satir(r, team_id):
    if r["h"] is None or r["a"] is None or team_id not in (r["home_id"], r["away_id"]):
        return None
    ev = team_id == r["home_id"]
    sc, co = (r["h"], r["a"]) if ev else (r["a"], r["h"])
    isc, ico = ((r["ht_h"], r["ht_a"]) if ev else (r["ht_a"], r["ht_h"]))
    return {"scored": sc, "conceded": co, "iy_scored": isc or 0, "iy_conceded": ico or 0,
            "total": r["h"] + r["a"], "is_home": ev, "win": sc > co}


def get_match_data(home_id, away_id, league_key=None):
    bos = {"home_general": [], "home_venue": [], "away_general": [], "away_venue": []}
    if not league_key:
        return bos
    an = analiz(league_key)
    if not an:
        return bos
    hm = [x for x in (_satir(r, int(home_id)) for r in an.get("v1", [])) if x][:12]
    am = [x for x in (_satir(r, int(away_id)) for r in an.get("v2", [])) if x][:12]
    return {"home_general": hm[:6], "home_venue": [m for m in hm if m["is_home"]][:6],
            "away_general": am[:6], "away_venue": [m for m in am if not m["is_home"]][:6]}


def get_team_matches_from_league(team_id, league_id, limit=20):
    an = analiz(league_id) or {}
    R = an.get("v1", []) + an.get("v2", [])
    return [x for x in (_satir(r, int(team_id)) for r in R) if x][:limit]


# ───────────────────────────── 1xBet ORANLARI
def _xb_bulten():
    if time.time() - _XB["t"] < 1800 and _XB["E"]:
        return _XB["E"]
    E = []
    try:
        C = _xb("/GetChampsZip?sport=3&lng=en&country=1").get("Value") or []
        for c in C:
            L = c.get("L") or ""
            if not c.get("GC") or any(k in L for k in ("Special", "Statistics", "Alternative", "Fantasy", "Cyber", "eSports", "3x3", "2K")):
                continue
            try:
                V = _xb(f"/Get1x2_VZip?sports=3&champs={c['LI']}&count=50&lng=en&mode=4&country=1&getEmpty=true").get("Value") or []
            except Exception:
                V = []
            E += [{"I": g["I"], "O1": g["O1"], "O2": g["O2"], "S": g.get("S"), "L": g.get("L")}
                  for g in V if g.get("O1") and g.get("O2") and g.get("S") and "(" not in g["O1"]]
            time.sleep(0.25)
    except Exception as e:
        print(f"[1xBet] bülten alınamadı: {e}")
    if E:
        _XB.update(t=time.time(), E=E)
    return _XB["E"]


_STOP = {"bc", "bk", "kk", "kb", "sc", "cb", "fc", "club", "basket", "basketball", "team", "the", "de", "do", "da", "del",
         "united", "city", "sport", "sports", "ac", "as", "cd", "ud", "cs", "bbc", "tsv", "sv", "ss", "pb", "b"}


def _nz(s):
    s = re.sub(r"[^a-z0-9]+", " ", (s or "").lower())
    return " ".join(w for w in s.split() if w not in _STOP)


def _benz(a, b):
    """isim benzerliği: tam metin oranı ile kelime örtüşmesinin büyüğü ('Fraport Skyliners' ~ 'Skyliners Frankfurt')"""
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


def _xb_esle(an, bulten=None):
    """NowGoal maçı -> 1xBet bülten maçı. NowGoal analiz sayfası saati kaba (günün sabit saati) olduğu için
    ±20 saat içinde isim benzerliğiyle eşleşir; maçın gerçek saati 1xBet'ten alınır."""
    t = an.get("ko_x") or datetime.datetime.fromisoformat(an["ko"]).timestamp()
    pen = 3 * 3600 if an.get("ko_x") else 20 * 3600     # Goaloo'dan gerçek saat varsa ±3 saat
    en = None
    for g in (bulten if bulten is not None else _xb_bulten()):
        if abs(g["S"] - t) > pen:
            continue
        s1, s2 = _benz(an["home"], g["O1"]), _benz(an["away"], g["O2"])
        if s1 >= 0.45 and s2 >= 0.45 and s1 + s2 >= 1.25 and (en is None or s1 + s2 > en[0]):
            en = (s1 + s2, g)
    return en[1] if en else None


def _gruplar(G):
    D = {}
    for ge in G.get("GE") or []:
        for a in ge.get("E") or []:
            for o in a:
                if o.get("C"):
                    D.setdefault(ge.get("G"), []).append(o)
    return D


def _dengeli(cift):
    """{çizgi: [o1, o2]} -> oranları birbirine en yakın çizgi"""
    tam = {k: v for k, v in cift.items() if v[0] and v[1]}
    if not tam:
        return None
    k = min(tam, key=lambda x: abs(tam[x][0] - tam[x][1]))
    return k, tam[k][0], tam[k][1]


def _au(D):
    au = {}
    for o in D.get(17, []):
        if o.get("T") in (9, 10) and o.get("P") is not None:
            au.setdefault(float(o["P"]), [None, None])[0 if o["T"] == 9 else 1] = o["C"]
    return _dengeli(au)


def get_odds(event_key):
    ek = str(event_key)
    c = _odds_cache.get(ek)
    if c and time.time() - c[0] < 900:
        return c[1]
    out = {}
    try:
        an = analiz(ek)
        bas = an and an.get("state") not in (None, 0)    # başladı/bitti: bültende yok, kayıtlı kapanış oranları
        g = _xb_esle(an) if an and an.get("ko") and not bas else None
        if g:
            G = _xb(f"/GetGameZip?id={g['I']}&lng=en&isSubGames=true&GroupEvents=true&countevents=500&grMode=4&partner=1&topGroups=&marketType=1").get("Value") or {}
            D = _gruplar(G)
            ms = {o["T"]: o["C"] for o in D.get(101, []) if o.get("T") in (401, 402)}
            if 401 in ms and 402 in ms:
                out.update(odd_home=ms[401], odd_away=ms[402], odd_draw=None)
            ah = {}
            for o in D.get(2, []):
                if o.get("T") == 7 and o.get("P") is not None:
                    ah.setdefault(float(o["P"]), [None, None])[0] = o["C"]
            for o in D.get(2, []):
                if o.get("T") == 8 and o.get("P") is not None and -float(o["P"]) in ah:
                    ah[-float(o["P"])][1] = o["C"]
            d = _dengeli(ah)
            if d:
                out.update(ah_line=d[0], ah_home=d[1], ah_away=d[2], ah_main_line=d[0], ah_main_home=d[1], ah_main_away=d[2])
            d = _au(D)
            if d:
                out.update(ou_line=d[0], ou_over=d[1], ou_under=d[2],
                           ou_lines_market=[{"line": d[0], "odd_over": d[1], "odd_under": d[2]}])
            iy = next((s.get("I") for s in (G.get("SG") or []) if (s.get("PN") or "").lower() in ("1 half", "1st half") and not s.get("TG")), None)
            if iy:
                try:
                    d = _au(_gruplar(_xb(f"/GetGameZip?id={iy}&lng=en&isSubGames=true&GroupEvents=true&countevents=250&grMode=4&partner=1&topGroups=&marketType=1").get("Value") or {}))
                    if d:
                        out.update(iy_ou_line=d[0], iy_over=d[1], iy_under=d[2],
                                   iy_ou_lines_market=[{"line": d[0], "odd_over": d[1], "odd_under": d[2]}])
                except Exception:
                    pass
            out["kaynak"] = f"1xBet · {g['O1']} - {g['O2']}"
            if an and (out.get("odd_home") or out.get("ou_line") or out.get("ah_line")):
                an["xb"] = dict(out, t=time.time())
                _yaz(an)
        if an and not (out.get("odd_home") or out.get("ou_line") or out.get("ah_line")) and an.get("xb"):
            out = {k: v for k, v in an["xb"].items() if k != "t"}
            out["kaynak"] = (out.get("kaynak") or "1xBet") + " (maç öncesi son)"
        if an:
            out["ng_ah_line"], out["ng_ou_line"] = an.get("ah_line"), an.get("ou_line")
    except Exception as e:
        print(f"[Odds] {ek} hata: {e}")
    print(f"[Odds] {ek} → MS:{out.get('odd_home')}/{out.get('odd_away')} | AH:{out.get('ah_line')} | OU:{out.get('ou_line')} | IY:{out.get('iy_ou_line')}")
    _odds_cache[ek] = (time.time(), out)
    return out
