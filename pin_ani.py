"""📌 PİN ANİ (04.12.2026 kullanıcı): Pinnacle'ın tam oranlarında AYNI ANDA 3+ seçeneğin birden düşmesi (iddaa ANİ'nin Pinnacle'ı).
Veri: PC'deki pin_topla.py -> /pin_al -> data/pin_full/{canli,onu}.json (canlı ~20 sn, maç öncesi ~2 dk'da bir tam bülten).
SANAL — bahis yok, sadece kayıt + sonuç.
  CANLI      : bir seçenek BİR ÖNCEKİ okumaya göre ≥%5 düştüyse "düştü". Skor/kırmızı kart değişmiş maç o turda sayılmaz (gol = doğal fiyat).
               Doğal düşüş sayılmaz: maç şu skorla biterse kazanacak (ya da iade olacak) seçenekler dışarıda.
  MAÇ ÖNCESİ : önümüzdeki 24 saat, bir önceki bültene göre ≥%5 düşüş.
  Aynı pazarın alternatif çizgileri TEK seçenek sayılır (2.5/2.75/3 Üst birlikte düşerse 1): grup = (devre, pazar, taraf, seçim);
  grupta en çok düşen çizgi kaydedilir. Aynı okumada ≥3 FARKLI grup düştüyse SİNYAL (maç başına canlı 10 dk, maç öncesi 60 dk'da bir).
Sonuç: Goaloo (bitmiş, iki takım adı eşleşmeli) -> yoksa kendi canlı takibimiz. Asya çeyrek çizgileri yarım kazanç/kayıpla hesaplanır.
  python3 pin_ani.py calis | rapor"""
import json, os, sqlite3, sys, time, traceback
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
DB = os.path.join(KOK, "data", "pin_ani.db")
OZET = os.path.join(KOK, "data", "pin_ani.json")
KAYNAK = os.path.join(KOK, "data", "pin_full")
TR = timezone(timedelta(hours=3))
ESIK, EN_AZ = 0.05, 3
SOGUK = {"canli": 600, "onu": 3600}
ARALIK = {"canli": 90, "onu": 420}          # iki okuma arası en çok bu kadar sn ise "aynı an" sayılır (PC kapanıp açılırsa sayılmaz)
O_SAAT = 24
TIPLER = ("moneyline", "spread", "total", "team_total")
_last = {"canli": {}, "onu": {}}


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS sinyal (id INTEGER PRIMARY KEY AUTOINCREMENT, tur TEXT, mid INTEGER, pid INTEGER, mac TEXT, lig TEXT,
                 t INTEGER, bas INTEGER, dk REAL, g1 INTEGER, g2 INTEGER, n INTEGER, h INTEGER, a INTEGER, ih INTEGER, ia INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS dusen (sid INTEGER, per INTEGER, tip TEXT, yan TEXT, sec TEXT, cizgi REAL, pazar TEXT, ad TEXT,
                 once REAL, oran REAL, dus REAL, ret REAL, kaz INTEGER)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_pd ON dusen(sid)")
    # 05.12 kullanıcı: CANLI KUPON — her düşen seçenek iddaa'da açıksa o anki iddaa oranıyla 50 ₺ sanal (kasa 10.000); oynanamayan "reddedildi"
    c.execute("""CREATE TABLE IF NOT EXISTS kupon (rid INTEGER PRIMARY KEY, sid INTEGER, t INTEGER, durum TEXT, neden TEXT, oran REAL, tutar REAL)""")
    # 05.12 kullanıcı: SEÇKİN KUPON — maç öncesinde sadece ✅ TEYİTLİ (düşüş sinyalden sonra %3+ sürdü) ve ⏰ ERKEN (maça 12+ sa kala sinyal)
    c.execute("""CREATE TABLE IF NOT EXISTS seckin (rid INTEGER PRIMARY KEY, sid INTEGER, t INTEGER, grup TEXT, durum TEXT, neden TEXT,
                 st TEXT, sov TEXT, sec TEXT, oran REAL, pin REAL, tutar REAL, kaz INTEGER)""")
    have_s = [r[1] for r in c.execute("PRAGMA table_info(sinyal)")]
    for k_, tip_ in (("idd_g1", "INTEGER"), ("idd_g2", "INTEGER"), ("skor_durum", "TEXT")):
        if k_ not in have_s:
            c.execute(f"ALTER TABLE sinyal ADD COLUMN {k_} {tip_}")
    have_k = [r[1] for r in c.execute("PRAGMA table_info(kupon)")]
    for k_, tip_ in (("st", "TEXT"), ("sov", "TEXT"), ("sec", "TEXT"), ("kaz", "INTEGER")):     # 05.12: iddaa seçeneği (çizgi eşlenmiş olabilir) + kendi sonucu
        if k_ not in have_k:
            c.execute(f"ALTER TABLE kupon ADD COLUMN {k_} {tip_}")
    # 05.12 kullanıcı: iddaa karşılığı (sinyal anı oranı + açık mı; canlıda 60/180 sn sonra) ve maç öncesi kapanış oranı
    have = [r[1] for r in c.execute("PRAGMA table_info(dusen)")]
    for k, tip in (("idd_iid", "INTEGER"), ("idd_st", "TEXT"), ("idd_sov", "TEXT"), ("idd_sec", "TEXT"), ("idd_durum", "TEXT"),
                   ("idd", "REAL"), ("idd60", "REAL"), ("idd180", "REAL"), ("kapanis", "REAL")):
        if k not in have:
            c.execute(f"ALTER TABLE dusen ADD COLUMN {k} {tip}")
    c.execute("""CREATE TABLE IF NOT EXISTS takip (pid INTEGER PRIMARY KEY, mac TEXT, bas INTEGER, g1 INTEGER, g2 INTEGER, ih INTEGER, ia INTEGER,
                 son_t INTEGER, bitti INTEGER DEFAULT 0)""")
    try:                                    # 05.12: önceki kuponlara iddaa seçeneği
        c.execute("""UPDATE kupon SET st=(SELECT idd_st FROM dusen WHERE dusen.rowid=kupon.rid), sov=(SELECT idd_sov FROM dusen WHERE dusen.rowid=kupon.rid),
                     sec=(SELECT idd_sec FROM dusen WHERE dusen.rowid=kupon.rid) WHERE st IS NULL""")
        c.commit()
    except sqlite3.OperationalError:
        pass
    try:                                    # 05.12: çift kayıt temizliği (aynı maç aynı anda iki sinyal) — bir kez
        c.execute("CREATE TABLE IF NOT EXISTS surum (ad TEXT PRIMARY KEY)")
        if not c.execute("SELECT 1 FROM surum WHERE ad='cift_0512'").fetchone():
            C = [r[0] for r in c.execute("""SELECT s.id FROM sinyal s WHERE EXISTS (SELECT 1 FROM sinyal z WHERE z.tur=s.tur AND z.pid=s.pid
                                            AND z.t=s.t AND z.id<s.id)""")]
            for sid in C:
                c.execute("DELETE FROM kupon WHERE sid=?", (sid,)); c.execute("DELETE FROM dusen WHERE sid=?", (sid,))
                c.execute("DELETE FROM sinyal WHERE id=?", (sid,))
            c.execute("INSERT INTO surum VALUES ('cift_0512')"); c.commit()
            if C:
                log(f"çift kayıt temizlendi: {len(C)} sinyal")
    except sqlite3.OperationalError as ex:
        log("çift temizlik HATA", ex)
    try:                                    # 05.12: "1 saat kala" denemesi geri alındı -> o sürümün reddettiği/beklettiği kuponlar eski haline (bir kez)
        c.execute("CREATE TABLE IF NOT EXISTS surum (ad TEXT PRIMARY KEY)")
        if not c.execute("SELECT 1 FROM surum WHERE ad='onu_geri_0512'").fetchone():
            c.execute("""UPDATE kupon SET durum='oynandı', neden=NULL, tutar=?,
                           oran=COALESCE((SELECT idd FROM dusen WHERE dusen.rowid=kupon.rid), oran)
                         WHERE (durum='bekliyor' OR neden IN ('maça 1 saatten fazla var', 'aynı seçenek zaten kuponda',
                                'maç başladı, 1 saat kala oynanamadı') OR neden LIKE '1 saat kala iddaa%'
                                OR (durum='oynandı' AND sid IN (SELECT id FROM sinyal WHERE tur='onu')))
                           AND (SELECT idd FROM dusen WHERE dusen.rowid=kupon.rid) > 1""", (KUPON_TUTAR,))
            from iddaa_ani import sonuc_hesap
            for rid, st, sov, sec, ih, ia, h, a in c.execute("""SELECT k.rid, k.st, k.sov, k.sec, s.ih, s.ia, s.h, s.a FROM kupon k
                    JOIN sinyal s ON s.id=k.sid WHERE s.tur='onu' AND k.durum='oynandı' AND s.h IS NOT NULL""").fetchall():
                k_ = sonuc_hesap("onu", st, sov or "", sec, ih, ia, h, a)
                c.execute("UPDATE kupon SET kaz=? WHERE rid=?", (None if k_ is None else int(k_), rid))
            c.execute("INSERT INTO surum VALUES ('onu_geri_0512')"); c.commit()
    except Exception as ex:
        log("geri alma HATA", type(ex).__name__, ex)
    try:                                    # 05.12: Goaloo U19/kadın karışması — son 30 saatin sonuçları bir kez yeniden hesaplanır
        c.execute("CREATE TABLE IF NOT EXISTS surum (ad TEXT PRIMARY KEY)")
        if not c.execute("SELECT 1 FROM surum WHERE ad='goaloo_ek_0512'").fetchone():
            S = [r[0] for r in c.execute("SELECT id FROM sinyal WHERE h IS NOT NULL AND bas > ?", (time.time() - 30 * 3600,))]
            for sid in S:
                c.execute("UPDATE sinyal SET h=NULL, a=NULL, ih=NULL, ia=NULL WHERE id=?", (sid,))
                c.execute("UPDATE dusen SET ret=NULL, kaz=NULL WHERE sid=?", (sid,))
                c.execute("UPDATE kupon SET kaz=NULL WHERE sid=?", (sid,))
                c.execute("UPDATE seckin SET kaz=NULL WHERE sid=?", (sid,))
            c.execute("INSERT INTO surum VALUES ('goaloo_ek_0512')"); c.commit()
            log(f"sonuçlar yeniden hesaplanacak: {len(S)} sinyal")
    except sqlite3.OperationalError as ex:
        log("yeniden hesap HATA", ex)
    return c


# ---------------------------------------------------------------- oranlar
def dec(p):
    try:
        p = float(p)
    except (TypeError, ValueError):
        return None
    if p >= 100:
        return round(1 + p / 100, 3)
    if p <= -100:
        return round(1 + 100 / -p, 3)
    return None


def _ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _skor(m):
    """canlı matchup -> (g1, g2, kırmızı ev, kırmızı dep, ilk yarı ev, ilk yarı dep)"""
    P = {p.get("alignment"): p for p in m.get("participants") or []}
    def g(al, k):
        try:
            return int(((P.get(al) or {}).get("state") or {}).get(k) or 0)
        except (TypeError, ValueError):
            return 0
    def iy(al):
        for s in (P.get(al) or {}).get("stats") or []:
            if s.get("period") == 1 and s.get("score") is not None:
                try:
                    return int(s["score"])
                except (TypeError, ValueError):
                    return None
        return None
    return g("home", "score"), g("away", "score"), g("home", "redCards"), g("away", "redCards"), iy("home"), iy("away")


def _dk(m):
    st = m.get("state") or {}
    for k in ("minutes", "minute", "elapsed"):
        try:
            if st.get(k) is not None:
                return float(st[k])
        except (TypeError, ValueError):
            pass
    return None


def oku(tur):
    """data/pin_full/<tur>.json -> (alindi, {mid: bilgi}, {anahtar: oran})  anahtar = (mid, devre, tip, yan, seçim, çizgi)"""
    v = json.load(open(os.path.join(KAYNAK, f"{tur}.json")))
    now = time.time()
    M = {}
    for m in v.get("matchups") or []:
        if m.get("type") != "matchup" or (m.get("units") or "Regular") != "Regular" or m.get("special"):
            continue
        bas = _ts(m.get("startTime") or (m.get("parent") or {}).get("startTime"))
        if tur == "canli":
            if not m.get("isLive"):
                continue
        elif m.get("isLive") or not bas or not (now + 120 < bas < now + O_SAAT * 3600):
            continue
        P = {p.get("alignment"): p.get("name") for p in m.get("participants") or []}
        if not P.get("home") or not P.get("away"):
            continue
        pid = m.get("parentId") or m["id"]
        # 05.12: canlıda aynı maç iki kez geliyor (ana maç + canlı kopyası, ikisi de isLive) -> maç başına tek kayıt, canlı kopya (parentId'li) öncelikli
        es = next((k for k, v in M.items() if v["pid"] == pid), None)
        if es is not None:
            if not m.get("parentId"):
                continue
            del M[es]
        M[m["id"]] = {"mac": f"{P['home']} - {P['away']}", "lig": ((m.get("league") or {}).get("name") or ""), "bas": bas,
                      "pid": m.get("parentId") or m["id"], "skor": _skor(m) if tur == "canli" else None, "dk": _dk(m) if tur == "canli" else None}
    O = {}
    for k in v.get("markets") or []:
        mid = k.get("matchupId")
        if mid not in M or k.get("status") != "open" or k.get("type") not in TIPLER or k.get("period") not in (0, 1):
            continue
        for p in k.get("prices") or []:
            d = dec(p.get("price"))
            des = p.get("designation")
            if not d or d <= 1 or des not in ("home", "away", "draw", "over", "under"):
                continue
            L = p.get("points") if k["type"] != "moneyline" else None
            if k["type"] != "moneyline" and L is None:
                continue
            O[(mid, k["period"], k["type"], k.get("side") or "", des, None if L is None else float(L))] = d
    return v.get("alindi") or os.path.getmtime(os.path.join(KAYNAK, f"{tur}.json")), M, O


# ---------------------------------------------------------------- adlar + sonuç
SEC = {"home": "1", "away": "2", "draw": "X", "over": "Üst", "under": "Alt"}


def pazar_ad(per, tip, yan):
    iy = "İY " if per == 1 else ""
    return iy + {"moneyline": "MS", "spread": "Handikap (Asya)", "total": "Alt/Üst",
                 "team_total": ("Ev" if yan == "home" else "Dep") + " Alt/Üst"}.get(tip, tip)


def sec_ad(tip, sec, L):
    if tip == "moneyline":
        return SEC.get(sec, sec)
    if tip == "spread":
        return f"{'Ev' if sec == 'home' else 'Dep'} {L:+g}"
    return f"{L:g} {SEC.get(sec, sec)}"


def getiri(per, tip, yan, sec, L, oran, h, a, ih, ia):
    """1 birim yatırımın geri dönüşü: oran (kazandı), 1 (iade), yarım kazanç/kayıp (çeyrek çizgi), 0 (kaybetti). None = hesaplanamaz"""
    if per == 1:
        if ih is None or ia is None:
            return None
        x, y = ih, ia
    else:
        x, y = h, a
    if x is None or y is None:
        return None
    if tip == "moneyline":
        s = "home" if x > y else "away" if y > x else "draw"
        return oran if sec == s else 0.0
    if L is None:
        return None
    def m(l):
        if tip == "spread":
            o, k = (x, y) if sec == "home" else (y, x)
            return o + l - k
        g = x + y if tip == "total" else (x if yan == "home" else y)
        return (g - l) if sec == "over" else (l - g)
    def r(l):
        z = m(l)
        return oran if z > 1e-9 else 1.0 if abs(z) <= 1e-9 else 0.0
    if abs((L * 4) % 2 - 1) < 1e-9:                     # .25 / .75 çeyrek çizgi: yarısı L-0.25, yarısı L+0.25
        return round((r(L - 0.25) + r(L + 0.25)) / 2, 4)
    return r(L)


# ---------------------------------------------------------------- iddaa karşılığı (05.12)
_IE = {"canli": {"t": 0, "L": []}, "onu": {"t": 0, "L": []}}
_TAKIP = []                                  # canlı: [(zaman, rowid, iid, (st, sov, sec), sütun)]


def _tok(ad):
    from iddaa_ani import _norm
    try:
        from toto_tab import _TR_EN
    except Exception:
        _TR_EN = {}
    return {_TR_EN.get(w, w) for w in _norm(ad)}


def idd_liste(tur):
    """iddaa etkinlikleri (canlı 60 sn, maç öncesi 10 dk önbellek): [(iid, ev_tok, dep_tok, bas)]"""
    import iddaa_ani as IA
    x = _IE[tur]
    if time.time() - x["t"] < (60 if tur == "canli" else 600) and x["L"]:
        return x["L"]
    try:
        E = [e for e in IA._events() if e.get("il")] if tur == "canli" else IA._events_onu()
        x["L"] = [(e["i"], _tok(e.get("hn")), _tok(e.get("an")), IA._bas(e)) for e in E if e.get("hn") and e.get("an")]
        x["t"] = time.time()
    except Exception as ex:
        log("iddaa liste HATA", tur, type(ex).__name__, str(ex)[:120])
    return x["L"]


def idd_esle(tur, mac, bas):
    """Pinnacle 'Ev - Dep' + başlama -> iddaa etkinlik no (iki takım eşleşmeli, başlama ±30 dk, tek aday)"""
    try:
        ev, dep = mac.split(" - ", 1)
    except ValueError:
        return None
    e, d = _tok(ev), _tok(dep)
    if not e or not d:
        return None
    A = []
    for i, ge, gd, b in idd_liste(tur):
        if not (e & ge) or not (d & gd):
            continue
        if bas and b and abs(b - bas) > 1800:
            continue
        A.append((len(e & ge) + len(d & gd), i))
    A.sort()
    if len(A) == 1 or (len(A) > 1 and A[-1][0] > A[-2][0]):
        return A[-1][1]
    return None


def idd_pazar(tur, per, tip, yan, sec, L):
    """Pinnacle seçeneği -> iddaa (st, sov, seçenek); karşılığı yoksa None (Asya handikap, çeyrek/tam çizgiler)"""
    ms = {"home": "1", "draw": "0", "away": "2"}
    au = {"over": "Üst", "under": "Alt"}
    if tip == "moneyline":
        st = {("canli", 0): "4", ("onu", 0): "1", ("onu", 1): "88"}.get((tur, per))
        return (st, "", ms[sec]) if st and sec in ms else None
    if L is None or sec not in au:
        return None
    # 05.12 kullanıcı: Asya çizgisi iddaa'nın en yakın x.5 çizgisine (2.25 / 2.75 -> 2.5; tam çizgide Üst bir alta, Alt bir üste: 3 Üst -> 2.5, 3 Alt -> 3.5)
    if abs(L - round(L)) < 1e-9:                                   # tam çizgi
        L = L - 0.5 if sec == "over" else L + 0.5
    elif abs((L * 2) % 2 - 1) > 1e-9:                              # çeyrek çizgi
        L = int(L) + 0.5
    if L < 0.5:
        return None
    if tip == "total":
        st = {("canli", 0): "14", ("onu", 0): "101", ("onu", 1): "60"}.get((tur, per))
    elif tip == "team_total" and tur == "onu":
        st = {(0, "home"): "603", (0, "away"): "604", (1, "home"): "722", (1, "away"): "723"}.get((per, yan))
    else:
        st = None
    return (st, f"{L:g}", au[sec]) if st else None


def idd_oranlar(iid):
    import iddaa_ani as IA
    d = IA.SI.get(IA.DETAY.format(iid), timeout=10).json().get("data") or {}
    O = IA.oranlar(d)
    kapali = {(str(m.get("st")), str(m.get("sov")) if m.get("sov") is not None else "") for m in d.get("m", []) or [] if m.get("s") != 1}
    _SKOR[iid] = IA._skor(d)                    # (ev, dep, dk, var) — 05.12: iddaa skoru (Pinnacle'la karşılaştırma)
    return O, kapali


_SKOR = {}
_SEC = [0.0]


def skor_durum(pin, idd):
    """Pinnacle skoru vs iddaa skoru -> aynı / iddaa önde (Pinnacle gol gecikmesi) / Pinnacle önde / farklı"""
    if not pin or not idd or None in pin[:2] or None in idd[:2]:
        return None
    p1, p2 = pin[:2]; i1, i2 = idd[:2]
    if (p1, p2) == (i1, i2):
        return "aynı"
    if i1 >= p1 and i2 >= p2:
        return "iddaa önde"
    if p1 >= i1 and p2 >= i2:
        return "Pinnacle önde"
    return "farklı"


def idd_kaydet(c, tur, sid, b):
    """sinyal anında: her düşen seçeneğin iddaa karşılığı ve oranı (durum: açık / kapalı / pazar yok / eşleşmedi / karşılık yok)"""
    R = c.execute("SELECT rowid, per, tip, yan, sec, cizgi FROM dusen WHERE sid=?", (sid,)).fetchall()
    iid = idd_esle(tur, b["mac"], b["bas"])
    O, kap = ({}, set())
    if iid:
        try:
            O, kap = idd_oranlar(iid)
        except Exception:
            iid = None
    if tur == "canli" and iid and _SKOR.get(iid) and _SKOR[iid][3]:
        isk = _SKOR[iid]
        c.execute("UPDATE sinyal SET idd_g1=?, idd_g2=?, skor_durum=? WHERE id=?",
                  (isk[0], isk[1], skor_durum(b.get("skor"), isk), sid))
    now = time.time()
    for rid, per, tip, yan, sec, L in R:
        k = idd_pazar(tur, per, tip, yan, sec, L)
        if not k:
            c.execute("UPDATE dusen SET idd_durum='karşılık yok' WHERE rowid=?", (rid,))
            _kupon(c, rid, sid, None, "karşılık yok")
            continue
        if not iid:
            c.execute("UPDATE dusen SET idd_durum='eşleşmedi', idd_st=?, idd_sov=?, idd_sec=? WHERE rowid=?", (*k, rid))
            _kupon(c, rid, sid, None, "eşleşmedi", k)
            continue
        v = O.get(k)
        du = "açık" if v else "kapalı" if (k[0], k[1]) in kap else "pazar yok"
        c.execute("UPDATE dusen SET idd_iid=?, idd_st=?, idd_sov=?, idd_sec=?, idd_durum=?, idd=? WHERE rowid=?", (iid, *k, du, v, rid))
        _kupon(c, rid, sid, v, du, k)                    # 05.12: maç öncesinde de (ayrı kasa)
        if tur == "canli" and du in ("açık", "kapalı"):
            _TAKIP.append((now + 60, rid, iid, k, "idd60"))
            _TAKIP.append((now + 180, rid, iid, k, "idd180"))
    c.commit()


KUPON_KASA, KUPON_TUTAR = 10000.0, 50.0
KUPON_KASA_ONU = 50000.0          # 05.12 kullanıcı: maç öncesi kupon kasası 50 bin (her düşene oynamaya devam)
_RED = {"kapalı": "iddaa'da pazar o an kapalı", "pazar yok": "iddaa'da bu çizgi/seçenek yok",
        "eşleşmedi": "maç iddaa'da bulunamadı", "karşılık yok": "iddaa'da karşılığı yok (Asya handikap, canlıda İY / takım Alt/Üst)"}


def _kupon(c, rid, sid, oran, du, k=None):
    st, sov, sec = k or (None, None, None)
    if du == "açık" and oran and oran > 1:
        c.execute("INSERT OR IGNORE INTO kupon (rid, sid, t, durum, neden, oran, tutar, st, sov, sec) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (rid, sid, int(time.time()), "oynandı", None, oran, KUPON_TUTAR, st, sov, sec))
    else:
        c.execute("INSERT OR IGNORE INTO kupon (rid, sid, t, durum, neden, oran, tutar, st, sov, sec) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (rid, sid, int(time.time()), "reddedildi", _RED.get(du, du), None, 0, st, sov, sec))


def kupon_ozet(c, tur="canli"):
    R = c.execute("""SELECT k.durum, k.neden, k.oran, k.tutar, k.kaz, d.pazar, d.ad, d.oran, d.dus, s.mac, s.lig, s.t, s.dk, s.bas, s.g1, s.g2,
                            s.h, s.a, d.idd60, k.sov, k.sec, s.skor_durum, s.idd_g1, s.idd_g2
                     FROM kupon k JOIN dusen d ON d.rowid=k.rid JOIN sinyal s ON s.id=k.sid WHERE s.tur=? ORDER BY k.t DESC, d.dus DESC""",
                  (tur,)).fetchall()
    O = [r for r in R if r[0] == "oynandı"]
    B = [r for r in O if r[4] is not None]
    net = sum(r[3] * (r[2] - 1) if r[4] else -r[3] for r in B)
    yat = sum(r[3] for r in B)
    red = {}
    for r in R:
        if r[0] == "reddedildi":
            red[r[1]] = red.get(r[1], 0) + 1
    PZ = {}
    for r in B:
        x = PZ.setdefault(r[5], [0, 0, 0.0])
        x[0] += 1; x[1] += r[4]; x[2] += (r[2] - 1) if r[4] else -1
    L = []
    # 05.12: liste reddedilenlerle dolmasın — oynananların hepsi (en yeni 400) + en yeni 100 reddedilen
    LR = sorted([r for r in R if r[0] == "oynandı"][:400] + [r for r in R if r[0] != "oynandı"][:100], key=lambda r: -r[11])
    for r in LR:
        du, ned, o, tt, kaz, pz, ad, po, dus, mac, lig, t, dk, bas, g1, g2, h, a, i60, ksov, ksec, sd, ig1, ig2 = r
        isec = f"{ksov} {ksec}".strip() if ksec else None
        gec = None if tur == "onu" else (_gecen((0, 0, 0, t, bas, None)) if bas else (int(dk) if dk is not None else None))    # başlamadan geçen süre (Pinnacle dk'sı devre içi olabiliyor)
        L.append({"durum": du, "neden": ned, "oran": o, "tutar": tt, "kaz": kaz if du == "oynandı" else None, "pazar": pz, "sec": ad,
                  "pin": po, "dus": dus, "isec": isec, "kalan": _sure(bas - t) if tur == "onu" and bas else None,
                  "bas": datetime.fromtimestamp(bas, TR).strftime("%d.%m %H:%M") if bas else None, "sd": sd, "iskor": None if ig1 is None else f"{ig1}-{ig2}", "mac": mac, "lig": lig, "t": datetime.fromtimestamp(t, TR).strftime("%d.%m %H:%M:%S"),
                  "dk": gec, "skor": None if g1 is None else f"{g1}-{g2}", "son": None if h is None else f"{h}-{a}", "i60": i60,
                  "net": None if kaz is None or du != "oynandı" else round(tt * (o - 1) if kaz else -tt)})
    acik = sum(r[3] for r in O if r[4] is None)
    SD = []
    for ad in ("aynı", "iddaa önde", "Pinnacle önde", "farklı", None):
        X = [r for r in B if r[21] == ad]
        if X:
            nt = sum(r[3] * (r[2] - 1) if r[4] else -r[3] for r in X); yt = sum(r[3] for r in X)
            SD.append({"ad": ad or "skor bilinmiyor", "n": len(X), "tut": sum(r[4] for r in X), "net": round(nt),
                       "roi": round(100 * nt / yt) if yt else 0, "ima": round(100 * sum(1 / r[2] for r in X) / len(X))})
    k0 = KUPON_KASA_ONU if tur == "onu" else KUPON_KASA
    return {"sd": SD, "kasa0": k0, "bakiye": round(k0 + net), "acik": round(acik), "net": round(net),
            "roi": round(100 * net / yat) if yat else None, "n": len(R), "oyn": len(O), "biten": len(B), "tut": sum(r[4] for r in B),
            "ima": round(100 * sum(1 / r[2] for r in B) / len(B)) if B else None,
            "red": sorted(red.items(), key=lambda z: -z[1]), "nred": sum(red.values()),
            "pazar": sorted([{"ad": k, "n": v[0], "tut": v[1], "roi": round(100 * v[2] / v[0])} for k, v in PZ.items()], key=lambda z: -z["n"]),
            "L": L}


SECKIN_KASA, SECKIN_ERKEN_SA, SECKIN_TEYIT, SECKIN_MAX_ORAN = 10000.0, 12, 0.97, 5.0


def seckin_kontrol(c):
    """maç öncesi, başlamamış maçlar: ERKEN (sinyal maça 12+ sa kala) ya da TEYİTLİ (Pinnacle son oranı sinyal oranından %3+ düşük)
    seçenek -> iddaa'nın O ANKİ oranıyla 50 ₺ (aynı maçta aynı iddaa seçeneği bir kez). Üst düşüşleri ve Pinnacle oranı 5+ alınmaz."""
    now = time.time()
    R = c.execute("""SELECT d.rowid, d.sid, s.pid, s.t, s.bas, d.pazar, d.sec, d.oran, d.kapanis, d.idd_iid, d.idd_st, d.idd_sov, d.idd_sec, d.idd_durum
                     FROM dusen d JOIN sinyal s ON s.id=d.sid
                     WHERE s.tur='onu' AND s.bas > ? AND d.rowid NOT IN (SELECT rid FROM seckin)""", (now,)).fetchall()
    cache = {}
    for rid, sid, pid, t, bas, pz, sec, oran, kap, iid, st, sov, isec, du in R:
        erken = bas - t >= SECKIN_ERKEN_SA * 3600
        teyit = bool(kap and kap <= oran * SECKIN_TEYIT)
        if not (erken or teyit):
            continue
        grup = "ERKEN + TEYİTLİ" if erken and teyit else "ERKEN" if erken else "TEYİTLİ"
        def yaz(durum, neden=None, o=None, tt=0.0):
            c.execute("INSERT OR IGNORE INTO seckin VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                      (rid, sid, int(now), grup, durum, neden, st, sov, isec, o, kap or oran, tt))
        R2 = c.execute("SELECT ad FROM dusen WHERE rowid=?", (rid,)).fetchone()
        if pz in ("Alt/Üst", "İY Alt/Üst") and R2 and "Üst" in R2[0]:
            yaz("reddedildi", "Üst düşüşü (geçmişte %12 tuttu)"); continue
        if oran > SECKIN_MAX_ORAN:
            yaz("reddedildi", "Pinnacle oranı 5+"); continue
        if not st:
            yaz("reddedildi", _RED.get(du, "iddaa'da karşılığı yok")); continue
        if not iid:
            yaz("reddedildi", _RED["eşleşmedi"]); continue
        if c.execute("""SELECT 1 FROM seckin k JOIN sinyal s ON s.id=k.sid WHERE s.pid=? AND k.st=? AND k.sov IS ? AND k.sec=? AND k.durum='oynandı'""",
                     (pid, st, sov, isec)).fetchone():
            yaz("reddedildi", "aynı seçenek zaten oynandı"); continue
        if iid not in cache:
            try:
                cache[iid] = idd_oranlar(iid)
            except Exception:
                cache[iid] = None
        if cache[iid] is None:
            continue                                            # iddaa'ya ulaşılamadı, sonraki turda tekrar
        v = cache[iid][0].get((st, sov or "", isec))
        if v and v > 1:
            yaz("oynandı", None, v, KUPON_TUTAR)
        else:
            yaz("reddedildi", "iddaa'da o an " + ("pazar kapalı" if (st, sov or "") in cache[iid][1] else "bu çizgi/seçenek yok"))
    c.commit()


def seckin_ozet(c):
    R = c.execute("""SELECT k.durum, k.neden, k.oran, k.tutar, k.kaz, d.pazar, d.ad, d.oran, d.dus, s.mac, s.lig, s.t, s.bas, s.h, s.a,
                            k.sov, k.sec, k.grup, k.pin, k.t
                     FROM seckin k JOIN dusen d ON d.rowid=k.rid JOIN sinyal s ON s.id=k.sid ORDER BY k.t DESC""").fetchall()
    O = [r for r in R if r[0] == "oynandı"]
    B = [r for r in O if r[4] is not None]
    net = sum(r[3] * (r[2] - 1) if r[4] else -r[3] for r in B)
    yat = sum(r[3] for r in B)
    red = {}
    for r in R:
        if r[0] == "reddedildi":
            red[r[1]] = red.get(r[1], 0) + 1
    def g(X):
        nt = sum(r[3] * (r[2] - 1) if r[4] else -r[3] for r in X); yt = sum(r[3] for r in X)
        return {"n": len(X), "tut": sum(r[4] for r in X), "net": round(nt), "roi": round(100 * nt / yt) if yt else 0,
                "ima": round(100 * sum(1 / r[2] for r in X) / len(X)) if X else 0}
    GR = [{"ad": ad, **g([r for r in B if r[17] == ad])} for ad in ("TEYİTLİ", "ERKEN", "ERKEN + TEYİTLİ") if any(r[17] == ad for r in B)]
    PZ = {}
    for r in B:
        x = PZ.setdefault(r[5], [0, 0, 0.0]); x[0] += 1; x[1] += r[4]; x[2] += (r[2] - 1) if r[4] else -1
    L = []
    for r in sorted(O[:400] + [r for r in R if r[0] != "oynandı"][:100], key=lambda r: -r[19]):
        du, ned, o, tt, kaz, pz, ad, po, dus, mac, lig, t, bas, h, a, ksov, ksec, grup, pin, kt = r
        L.append({"durum": du, "neden": ned, "oran": o, "tutar": tt, "kaz": kaz if du == "oynandı" else None, "pazar": pz, "sec": ad,
                  "pin": po, "dus": dus, "isec": f"{ksov} {ksec}".strip() if ksec else None, "grup": grup, "pinson": pin,
                  "mac": mac, "lig": lig, "t": datetime.fromtimestamp(kt, TR).strftime("%d.%m %H:%M:%S"),
                  "kalan": _sure(bas - t) if bas else None, "bas": datetime.fromtimestamp(bas, TR).strftime("%d.%m %H:%M") if bas else None,
                  "dk": None, "skor": None, "son": None if h is None else f"{h}-{a}", "i60": None, "sd": None, "iskor": None,
                  "net": None if kaz is None or du != "oynandı" else round(tt * (o - 1) if kaz else -tt)})
    return {"sd": [], "grup": GR, "kasa0": SECKIN_KASA, "bakiye": round(SECKIN_KASA + net), "acik": round(sum(r[3] for r in O if r[4] is None)),
            "net": round(net), "roi": round(100 * net / yat) if yat else None, "n": len(R), "oyn": len(O), "biten": len(B),
            "tut": sum(r[4] for r in B), "ima": round(100 * sum(1 / r[2] for r in B) / len(B)) if B else None,
            "red": sorted(red.items(), key=lambda z: -z[1]), "nred": sum(red.values()), "nbek": 0,
            "pazar": sorted([{"ad": k, "n": v[0], "tut": v[1], "roi": round(100 * v[2] / v[0])} for k, v in PZ.items()], key=lambda z: -z["n"]),
            "L": L}


def idd_takip(c):
    """canlı: sinyalden 60 / 180 sn sonra iddaa'nın aynı seçenekteki oranı (iddaa da düştü mü, kaç sn geriden geliyor)"""
    now = time.time()
    hazir = [x for x in _TAKIP if x[0] <= now]
    if not hazir:
        return
    _TAKIP[:] = [x for x in _TAKIP if x[0] > now]
    cache = {}
    for _, rid, iid, k, kol in hazir:
        if iid not in cache:
            try:
                cache[iid] = idd_oranlar(iid)[0]
            except Exception:
                cache[iid] = None
        if cache[iid] is not None:
            c.execute(f"UPDATE dusen SET {kol}=? WHERE rowid=?", (cache[iid].get(k) or 0, rid))     # 0 = o an kapalı
    c.commit()


def kapanis_guncelle(c, M, O):
    """maç öncesi: başlamamış sinyallerin düşen seçeneklerinin son görülen Pinnacle oranı = kapanış"""
    now = time.time()
    R = c.execute("""SELECT d.rowid, s.mid, d.per, d.tip, d.yan, d.sec, d.cizgi FROM dusen d JOIN sinyal s ON s.id=d.sid
                     WHERE s.tur='onu' AND s.bas > ?""", (now,)).fetchall()
    for rid, mid, per, tip, yan, sec, L in R:
        v = O.get((mid, per, tip, yan or "", sec, L))
        if v:
            c.execute("UPDATE dusen SET kapanis=? WHERE rowid=?", (v, rid))
    c.commit()


# ---------------------------------------------------------------- tespit
_ON = {"canli": None, "onu": None}        # bir önceki okuma: (alindi, M, O)
_SON = {}                                  # (tur, mid) -> son sinyal t


def tara(c, tur):
    yol = os.path.join(KAYNAK, f"{tur}.json")
    if not os.path.exists(yol):
        return 0, 0
    on = _ON[tur]
    if on and os.path.getmtime(yol) <= on[3]:
        return None
    mt = os.path.getmtime(yol)
    al, M, O = oku(tur)
    n_sin = 0
    if tur == "canli":
        _takip(c, M)
    else:
        try:
            kapanis_guncelle(c, M, O)
        except Exception as ex:
            log("HATA kapanış", type(ex).__name__, str(ex)[:120])
    if on and 0 < al - on[0] <= ARALIK[tur]:
        _, Mo, Oo, _ = on
        G = {}                                                   # mid -> {grup: (anahtar, önce, şimdi, düşüş)}
        for k, v in O.items():
            o = Oo.get(k)
            if not o or o <= v:
                continue
            d = (o - v) / o
            if d < ESIK:
                continue
            mid, per, tip, yan, sec, L = k
            if tur == "canli":
                s, so = M[mid]["skor"], (Mo.get(mid) or {}).get("skor")
                if not so or s[:4] != so[:4]:                    # gol / kırmızı kart oldu -> fiyat doğal değişti
                    continue
                r = getiri(per, tip, yan, sec, L, v, s[0], s[1], s[0], s[1])
                if r is None or r >= 1:                          # şu skorla bitse kazanır/iade -> doğal düşüş
                    continue
            g = (per, tip, yan, sec)
            x = G.setdefault(mid, {})
            if g not in x or d > x[g][3]:
                x[g] = (k, o, v, d)
        t = time.time()
        for mid, x in G.items():
            pk = (tur, M[mid]["pid"])                           # bekleme maç başına (pid), matchup başına değil
            if len(x) >= EN_AZ and t - _SON.get(pk, 0) > SOGUK[tur]:
                _SON[pk] = t
                sid = _yaz(c, tur, mid, M[mid], x); n_sin += 1
                try:
                    idd_kaydet(c, tur, sid, M[mid])
                except Exception as ex:
                    log("HATA iddaa karşılığı", type(ex).__name__, str(ex)[:150])
    _ON[tur] = (al, M, O, mt)
    _last[tur] = {"at": int(time.time()), "mac": len(M), "secenek": len(O), "yeni": n_sin, "veri": int(al)}
    return len(M), n_sin


def _yaz(c, tur, mid, b, x):
    s = b.get("skor") or (None, None)
    cur = c.execute("INSERT INTO sinyal (tur, mid, pid, mac, lig, t, bas, dk, g1, g2, n) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (tur, mid, b["pid"], b["mac"], b["lig"], int(time.time()), int(b["bas"]) if b["bas"] else None, b.get("dk"), s[0], s[1], len(x)))
    sid = cur.lastrowid
    for (k, o, v, d) in x.values():
        _, per, tip, yan, sec, L = k
        c.execute("INSERT INTO dusen (sid, per, tip, yan, sec, cizgi, pazar, ad, once, oran, dus) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (sid, per, tip, yan, sec, L, pazar_ad(per, tip, yan), sec_ad(tip, sec, L), o, v, round(d, 4)))
    c.commit()
    _ = sid
    log(f"📌 {'CANLI' if tur == 'canli' else 'MAÇ ÖNCESİ'} {b['mac']}{' ' + str(s[0]) + '-' + str(s[1]) if tur == 'canli' else ''} · {len(x)} seçenek: "
        + ", ".join(f"{pazar_ad(k[1], k[2], k[3])} {sec_ad(k[2], k[4], k[5])} {o:g}->{v:g}" for (k, o, v, d) in list(x.values())[:6]))
    return sid


def _takip(c, M):
    """canlı skor takibi (Goaloo'da bulunamayan maçlar için yedek sonuç). ilk yarı: Pinnacle devre istatistiği"""
    now = int(time.time())
    gor = set()
    for mid, b in M.items():
        g1, g2, _, _, ih, ia = b["skor"]
        gor.add(b["pid"])
        c.execute("""INSERT INTO takip (pid, mac, bas, g1, g2, ih, ia, son_t, bitti) VALUES (?,?,?,?,?,?,?,?,0)
                     ON CONFLICT(pid) DO UPDATE SET g1=excluded.g1, g2=excluded.g2, ih=COALESCE(excluded.ih, takip.ih),
                     ia=COALESCE(excluded.ia, takip.ia), son_t=excluded.son_t, bitti=0""",
                  (b["pid"], b["mac"], int(b["bas"]) if b["bas"] else None, g1, g2, ih, ia, now))
    # canlı listeden düşen + başlamasının üstünden 100+ dk geçmiş = bitti (son görülen skor)
    for pid, bas, son_t in c.execute("SELECT pid, bas, son_t FROM takip WHERE bitti=0").fetchall():
        if pid not in gor and now - son_t > 300 and bas and son_t - bas > 100 * 60:
            c.execute("UPDATE takip SET bitti=1 WHERE pid=?", (pid,))
        elif pid not in gor and now - son_t > 6 * 3600:
            c.execute("UPDATE takip SET bitti=-1 WHERE pid=?", (pid,))
    c.commit()


def sonuclandir(c):
    from iddaa_ani import goaloo_sonuc
    now = time.time()
    for sid, tur, pid, mac, bas, t in c.execute("SELECT id, tur, pid, mac, bas, t FROM sinyal WHERE h IS NULL").fetchall():
        if bas and now < bas + 100 * 60:                       # maç bitmiş olamaz
            continue
        r = None
        iid = c.execute("SELECT MAX(idd_iid) FROM dusen WHERE sid=?", (sid,)).fetchone()[0]
        if iid:                                                 # 05.12: önce iddaa'nın kendi sonucu (eşleşen maç no ile)
            try:
                import iddaa_skor
                r = iddaa_skor.sonuc(iid)
            except Exception:
                r = None
        if not r or r[0] is None:
            try:
                r = goaloo_sonuc(mac, bas)
            except Exception:
                r = None
        if not r or r[0] is None:
            t_ = c.execute("SELECT g1, g2, ih, ia FROM takip WHERE pid=? AND bitti=1", (pid,)).fetchone()
            if t_ and (now > (bas or t) + 150 * 60):            # Goaloo'ya biraz zaman tanı, sonra kendi takibimiz
                r = t_
        if not r or r[0] is None:
            continue
        h, a, ih, ia = r
        c.execute("UPDATE sinyal SET h=?, a=?, ih=?, ia=? WHERE id=?", (h, a, ih, ia, sid))
        for rid, per, tip, yan, sec, L, oran in c.execute("SELECT rowid, per, tip, yan, sec, cizgi, oran FROM dusen WHERE sid=?", (sid,)).fetchall():
            g = getiri(per, tip, yan, sec, L, oran, h, a, ih, ia)
            k = None if g is None or abs(g - 1) < 1e-9 else int(g > 1)
            c.execute("UPDATE dusen SET ret=?, kaz=? WHERE rowid=?", (g, k, rid))
        try:
            from iddaa_ani import sonuc_hesap
            for rid, st, sov, sec in c.execute("SELECT rid, st, sov, sec FROM kupon WHERE sid=? AND durum='oynandı'", (sid,)).fetchall():
                k_ = sonuc_hesap(tur, st, sov or "", sec, ih, ia, h, a)
                c.execute("UPDATE kupon SET kaz=? WHERE rid=?", (None if k_ is None else int(k_), rid))
            for rid, st, sov, sec in c.execute("SELECT rid, st, sov, sec FROM seckin WHERE sid=? AND durum='oynandı'", (sid,)).fetchall():
                k_ = sonuc_hesap(tur, st, sov or "", sec, ih, ia, h, a)
                c.execute("UPDATE seckin SET kaz=? WHERE rid=?", (None if k_ is None else int(k_), rid))
        except Exception as ex:
            log("HATA kupon sonuç", type(ex).__name__, str(ex)[:120])
    c.commit()


# ---------------------------------------------------------------- özet (sayfa)
def _kz(R):
    """R: [(oran, ret)] -> {n, tut, roi, o, beklenen, gercek} (iade olanlar sayılmaz)"""
    R = [x for x in R if x[1] is not None and abs(x[1] - 1) > 1e-9]
    if not R:
        return {"n": 0}
    n = len(R); w = sum(1 for _, r in R if r > 1)
    return {"n": n, "tut": w, "roi": round(100 * sum(r - 1 for _, r in R) / n), "o": round(sum(o for o, _ in R) / n, 2),
            "beklenen": round(100 * sum(1 / o for o, _ in R) / n), "gercek": round(100 * w / n)}


def idd_ozet(X, tur):
    """iddaa karşılığı + (maç öncesi) kapanış özeti — sadece 05.12 sonrası kayıtlı satırlar"""
    Y = [x for x in X if x.get("idu") and x["idu"] != "karşılık yok"]
    o = {"n": len(Y), "esles": sum(1 for x in Y if x["idu"] != "eşleşmedi"), "acik": 0}
    A = [x for x in Y if x["idu"] == "açık" and x.get("idd")]
    o["acik"] = len(A)
    if A:
        o["fark"] = round(100 * (sum(x["idd"] / x["oran"] for x in A) / len(A) - 1), 1)       # iddaa, Pinnacle'ın yeni oranından % kaç yüksek
        o["yuksek"] = round(100 * sum(1 for x in A if x["idd"] > x["oran"]) / len(A))
        B = [x for x in A if x.get("kaz") is not None]
        o["biten"] = len(B)
        if B:
            o["tut"] = sum(x["kaz"] for x in B)
            o["roi"] = round(100 * sum((x["idd"] - 1) if x["kaz"] else -1 for x in B) / len(B))
        if tur == "canli":
            for kol, ad in (("i60", "s60"), ("i180", "s180")):
                Z = [x for x in A if x.get(kol) is not None]
                if Z:
                    o[ad] = {"n": len(Z), "dustu": round(100 * sum(1 for x in Z if 0 < x[kol] < x["idd"] * 0.995) / len(Z)),
                             "kapandi": round(100 * sum(1 for x in Z if not x[kol]) / len(Z)),
                             "ayni": round(100 * sum(1 for x in Z if x[kol] and x[kol] >= x["idd"] * 0.995) / len(Z))}
    if tur == "onu":
        K = [x for x in X if x.get("kap")]
        if K:
            o["kap"] = {"n": len(K), "devam": round(100 * sum(1 for x in K if x["kap"] < x["oran"] * 0.995) / len(K)),
                        "geri": round(100 * sum(1 for x in K if x["kap"] > x["oran"] * 1.005) / len(K)),
                        "ek": round(100 * sum((x["oran"] - x["kap"]) / x["oran"] for x in K) / len(K), 1)}
    return o


def _sure(z):
    z = max(0, int(z))
    return (f"{z // 3600} sa " if z >= 3600 else "") + f"{z % 3600 // 60} dk {z % 60} sn"


def ozet(c):
    out = {"at": int(time.time())}
    for tur in ("canli", "onu"):
        S = c.execute("SELECT id, mac, lig, t, bas, dk, g1, g2, n, h, a, ih, ia FROM sinyal WHERE tur=? ORDER BY t DESC", (tur,)).fetchall()
        Dm = {}
        for sid, pazar, ad, once, oran, dus, ret, kaz, idu, idd, i60, i180, kap in c.execute(
                """SELECT d.sid, d.pazar, d.ad, d.once, d.oran, d.dus, d.ret, d.kaz, d.idd_durum, d.idd, d.idd60, d.idd180, d.kapanis
                   FROM dusen d JOIN sinyal s ON s.id=d.sid WHERE s.tur=?""", (tur,)):
            Dm.setdefault(sid, []).append({"pazar": pazar, "sov": "", "sec": ad, "once": once, "oran": oran, "dus": dus, "ret": ret, "kaz": kaz,
                                           "idu": idu, "idd": idd, "i60": i60, "i180": i180, "kap": kap})
        biten = [s for s in S if s[9] is not None]
        R = lambda f: [(x["oran"], x["ret"]) for s in biten for x in Dm.get(s[0], []) if f(s, x)]
        satir = [("TOPLAM", R(lambda s, x: True))]
        for a_, b_, ad in ((3, 3, "3 seçenek"), (4, 5, "4–5 seçenek"), (6, 999, "6+ seçenek")):
            satir.append((ad, R(lambda s, x, a_=a_, b_=b_: a_ <= s[8] <= b_)))
        for a_, b_, ad in ((0, 0.08, "düşüş %5–8"), (0.08, 0.15, "%8–15"), (0.15, 9, "%15+")):
            satir.append((ad, R(lambda s, x, a_=a_, b_=b_: a_ <= (x["dus"] or 0) < b_)))
        for a_, b_, ad in ((1, 1.6, "oran <1.60"), (1.6, 2.5, "1.60–2.50"), (2.5, 5, "2.50–5"), (5, 999, "5+")):
            satir.append((ad, R(lambda s, x, a_=a_, b_=b_: a_ <= x["oran"] < b_)))
        if tur == "onu":
            for a_, b_, ad in ((0, 1, "maça <1 sa"), (1, 6, "maça 1–6 sa"), (6, 99, "maça 6+ sa")):
                satir.append((ad, R(lambda s, x, a_=a_, b_=b_: s[4] and a_ * 3600 <= s[4] - s[3] < b_ * 3600)))
        else:
            for a_, b_, ad in ((0, 46, "maçın 0–45. dk"), (46, 76, "46–75. dk"), (76, 999, "76+. dk")):
                satir.append((ad, R(lambda s, x, a_=a_, b_=b_: s[4] and a_ <= _gecen(s) < b_)))
        PZ = {}
        for s in biten:
            for x in Dm.get(s[0], []):
                PZ.setdefault(x["pazar"], []).append((x["oran"], x["ret"]))
        pazar = sorted(((k, _kz(v)) for k, v in PZ.items()), key=lambda z: -z[1].get("n", 0))
        L = []
        for s in S[:250]:
            sid, mac, lig, t, bas, dk, g1, g2, n, h, a, ih, ia = s
            gec = _gecen(s) if tur == "canli" else None
            L.append({"mac": mac, "lig": lig, "t": datetime.fromtimestamp(t, TR).strftime("%d.%m %H:%M:%S"),
                      "dk": int(dk) if dk is not None else gec, "skor": None if g1 is None else f"{g1}-{g2}", "n": n,
                      "kalan": _sure(bas - t) if bas and tur == "onu" else None,
                      "kalan_sa": round((bas - t) / 3600, 2) if bas and tur == "onu" else None,
                      "bas": datetime.fromtimestamp(bas, TR).strftime("%d.%m %H:%M") if bas else None, "bas_ts": bas,
                      "son": None if h is None else f"{h}-{a}" + (f" (İY {ih}-{ia})" if ih is not None else ""),
                      "sonucsuz": h is None and time.time() > (bas or t) + 4 * 3600,
                      "link": "https://www.pinnacle.com/en/soccer/matchups/live/" if tur == "canli" else "https://www.pinnacle.com/en/soccer/matchups/",
                      "d": sorted(Dm.get(sid, []), key=lambda x: -(x["dus"] or 0))})
        out[tur] = {"idd": idd_ozet([x for s in S for x in Dm.get(s[0], [])], tur), "n": len(S), "biten": len(biten), "tablo": [{"ad": ad, **_kz(R_)} for ad, R_ in satir],
                    "pazar": [{"ad": k, **v} for k, v in pazar[:25]], "L": L, "durum": _last.get(tur) or {}}
    try:
        out["kupon"] = kupon_ozet(c, "canli")
        out["kupon_onu"] = kupon_ozet(c, "onu")
        out["seckin"] = seckin_ozet(c)
    except Exception as ex:
        log("HATA kupon özet", type(ex).__name__, str(ex)[:150])
    json.dump(out, open(OZET + ".tmp", "w"), ensure_ascii=False); os.replace(OZET + ".tmp", OZET)
    return out


def _gecen(s):
    """canlı sinyal: Pinnacle dakika vermezse başlamadan geçen süre (devre arası düşülerek, yaklaşık)"""
    if s[5] is not None:
        return int(s[5])
    if not s[4]:
        return None
    z = (s[3] - s[4]) / 60
    return int(z if z <= 47 else max(45, z - 15))


# ---------------------------------------------------------------- döngü
def calis():
    log(f"📌 PİN ANİ başladı · aynı anda ≥{EN_AZ} farklı seçenek ≥%{ESIK * 100:.0f} düşüş · kaynak {KAYNAK} · SANAL")
    c = db()
    t_oz = 0
    while True:
        for tur in ("canli", "onu"):
            try:
                r = tara(c, tur)
                if r and r[1]:
                    log(f"{tur}: {r[0]} maç · yeni sinyal {r[1]}")
            except Exception as ex:
                log("HATA", tur, type(ex).__name__, str(ex)[:200]); traceback.print_exc()
        try:
            idd_takip(c)
            if time.time() - _SEC[0] > 60:
                _SEC[0] = time.time(); seckin_kontrol(c)
        except Exception as ex:
            log("HATA iddaa takip", type(ex).__name__, str(ex)[:120])
        if time.time() - t_oz > 60:
            t_oz = time.time()
            try:
                sonuclandir(c); ozet(c)
            except Exception as ex:
                log("HATA özet", type(ex).__name__, str(ex)[:200])
        time.sleep(3)


def rapor():
    o = ozet(db())
    for tur, ad in (("canli", "CANLI"), ("onu", "MAÇ ÖNCESİ")):
        x = o[tur]
        print(f"\n== {ad} · sinyal {x['n']} · biten {x['biten']} · son okuma {x['durum']}")
        for r in x["tablo"]:
            if r.get("n"):
                print(f"   {r['ad']:14} {r['n']:4} seçenek · tuttu {r['tut']:4} (%{r['gercek']:3}, ima %{r['beklenen']:3}) · ort {r['o']:5.2f} · ROI %{r['roi']:+4}")


if __name__ == "__main__":
    (calis if (sys.argv[1:] or ["rapor"])[0] == "calis" else rapor)()
