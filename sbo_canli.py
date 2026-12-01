"""SBOBET CANLI Alt/Üst — NowGoal'den (01.12.2026 kullanıcı: PİNN'e ikinci keskin kaynak; m7_bot'taki NowGoal kodundan uyarlandı).
Kaynak: nowgoal.net/ajax/soccerajax?type=14&t=13&id=<maç> -> roddsList içinde cid=31 (SBOBET): g çizgi, u üst, d alt (HK oranı, +1 ondalık).
Sadece ANA Alt/Üst çizgisi gelir; skor gelmez (skor 1xbet'ten). Maç sonucu (1X2) yok -> SBOBET sekmelerinde sadece Alt/Üst sinyalleri olur.
Maç adları: NowGoal sitemap'indeki maç no'ları için takım adları bir kez okunur ve /root/iddaa-bot/m7_ad.db (ngad tablosu, m7_bot ile ortak) içinde tutulur.
Arayüz: canli(istek_idler) -> {ngid: {ev, dep, cizgi, ust, alt, t}} · esle(ev, dep) -> ngid · rapor()."""
import os, re, sqlite3, threading, time
from concurrent.futures import ThreadPoolExecutor

import requests

KOK = os.path.dirname(os.path.abspath(__file__))
AD_DB = os.path.join(os.path.dirname(KOK), "iddaa-bot", "m7_ad.db")
# 01.12: nowgoal.world kapalı — maç listesi ve oran için yedek adresler sırayla denenir, çalışan kullanılır (Goaloo = NowGoal'ın kardeş sitesi)
SITEMAPS = ("https://www.goaloo.com/football/match/sitemap.xml", "https://www.goaloo.mobi/football/match/sitemap.xml", "https://www.goaloo.com/sitemap.xml",
            "https://www.nowgoal.net/football/match/sitemap.xml", "https://www.nowgoal.world/football/match/sitemap.xml", "https://www.nowgoal.net/sitemap.xml")
# 01.12 kullanıcı: öncelik GOALOO (hızlı taraf) — çalışmazsa NowGoal
SAYFA = ("https://www.goaloo.com/oddscomp/{}", "https://www.nowgoal.net/oddscomp/{}")
ODDSL = ("https://www.goaloo.com/ajax/soccerajax?type=14&t=13&id={}&h=0", "https://www.nowgoal.net/ajax/soccerajax?type=14&t=13&id={}&h=0")
_cal = {"site": None, "sayfa": 0, "odds": 0}
SBO = 31
ARALIK = 5                  # aynı maçın oranı en fazla 5 sn'de bir
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest"})
_d = {"at": None, "hata": None, "istek": 0, "mac": 0, "isim": 0, "liste": 0, "durum": "başlamadı", "E": {}, "son": {}}
_lock = threading.Lock()
_db = None
NG_RE = (re.compile(r"Nowgoal\s+(.+?)\s+vs\s+(.+?)\s+Live Score", re.S), re.compile(r"<title>\s*(.+?)\s+vs\s+(.+?)\s*(?:Live|Odds|-|\||\(|<)", re.S))


def _c():
    global _db
    if _db is None:
        os.makedirs(os.path.dirname(AD_DB), exist_ok=True)
        _db = sqlite3.connect(AD_DB, timeout=30, check_same_thread=False)
        _db.execute("CREATE TABLE IF NOT EXISTS ngad (id TEXT PRIMARY KEY, ta TEXT, tb TEXT)")
    return _db


def _isim_dongu():
    """sitemap'teki maç no'ları için takım adlarını bir kez öğrenir (sn'de ~1 istek)"""
    while True:
        try:
            L = []
            for u_ in SITEMAPS:                         # ilk çalışan maç listesi
                try:
                    x = S.get(u_, timeout=12).text
                    L = list(dict.fromkeys(m[-1] for u in re.findall(r"<loc>([^<]+)</loc>", x) for m in [re.findall(r"(\d{6,})", u)] if m))
                except Exception:
                    L = []
                if len(L) > 50:
                    _cal["site"] = u_; break
            if not L:
                _d["durum"] = "maç listesi hiçbir adreste yok"; time.sleep(300); continue
            _d["liste"] = len(L)
            with _lock:
                var = {r[0] for r in _c().execute("SELECT id FROM ngad")}
            yeni = [i for i in L if i not in var]
            for k, i in enumerate(yeni, 1):
                _d["durum"] = f"isimler {k}/{len(yeni)}"
                ta = tb = ""
                for k_ in (_cal["sayfa"], 1 - _cal["sayfa"]):
                    try:
                        h = S.get(SAYFA[k_].format(i), timeout=10).text
                        for rx in NG_RE + (re.compile(r"(?:Goaloo|GOALOO)\s+(.+?)\s+vs\s+(.+?)\s+(?:Live|Odds)", re.S),):
                            m = rx.search(h)
                            if m:
                                ta, tb = (re.sub(r"<[^>]+>|\s+", " ", v).strip() for v in m.groups()); break
                    except Exception:
                        pass
                    if ta:
                        _cal["sayfa"] = k_; break
                with _lock:
                    _c().execute("INSERT OR REPLACE INTO ngad VALUES (?,?,?)", (i, ta, tb)); _c().commit()
                time.sleep(1)
            with _lock:
                _d["isim"] = _c().execute("SELECT COUNT(*) FROM ngad WHERE ta!=''").fetchone()[0]
            _d["durum"] = f"liste {len(L)} ({(_cal['site'] or '')[8:30]}) · isim {_d['isim']}"
        except Exception as ex:
            _d["durum"] = f"isim hata {type(ex).__name__}"
        time.sleep(120)


_bas = []


def basla():
    if not _bas:
        _bas.append(1)
        threading.Thread(target=_isim_dongu, daemon=True).start()


_adlar = {"t": 0, "R": []}


def adlar():
    if time.time() - _adlar["t"] > 60:
        with _lock:
            _adlar["R"] = _c().execute("SELECT id, ta, tb FROM ngad WHERE ta!='' ORDER BY CAST(id AS INTEGER) DESC").fetchall()
        _adlar["t"] = time.time()
    return _adlar["R"]


def _oran(i):
    _d["istek"] += 1
    L = None
    for k_ in (_cal["odds"], 1 - _cal["odds"]):
        try:
            L = S.get(ODDSL[k_].format(i), headers={"Referer": SAYFA[k_].format(i)}, timeout=6).json()["Data"]["roddsList"]
            _cal["odds"] = k_; break
        except Exception:
            L = None
    if L is None:
        return None
    o = next((x["odds"] for x in L if x.get("cid") == SBO), None)
    if o and o.get("u") and o.get("g") and o.get("d"):
        return {"cizgi": float(o["g"]), "ust": round(float(o["u"]) + 1, 3), "alt": round(float(o["d"]) + 1, 3), "t": time.time()}
    return None


def canli(idler):
    """istenen NowGoal maç no'larının SBOBET ana Alt/Üst oranı (5 sn önbellek)"""
    basla()
    yap = [i for i in idler if time.time() - _d["son"].get(i, 0) >= ARALIK]
    for i in yap:
        _d["son"][i] = time.time()

    def f(i):
        try:
            return i, _oran(i)
        except Exception:
            return i, None
    try:
        with ThreadPoolExecutor(8) as ex:
            for i, r in ex.map(f, yap):
                if r:
                    _d["E"][i] = r
        _d.update(at=time.time(), hata=None)
    except Exception as ex:
        _d["hata"] = f"{type(ex).__name__}: {str(ex)[:120]}"
    for k in [k for k, v in _d["E"].items() if time.time() - v["t"] > 600]:
        del _d["E"][k]
    _d["mac"] = len([i for i in idler if i in _d["E"]])
    return {i: _d["E"][i] for i in idler if i in _d["E"]}


def rapor():
    return dict({k: _d[k] for k in ("at", "hata", "istek", "mac", "isim", "liste", "durum")}, site=_cal["site"], odds=ODDSL[_cal["odds"]][8:30])
