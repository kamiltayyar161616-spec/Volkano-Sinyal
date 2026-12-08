"""⚡ iddaa ANİ (03.12.2026 kullanıcı): iddaa'nın kendi oranlarında AYNI ANDA 3+ seçeneğin birden düşmesi = "iddaa bir şey biliyor".
SANAL — bahis yapmaz, sadece kaydeder ve sonuçlandırır. İki ayrı bölüm:
  CANLI      : bütün canlı maçlar, bütün pazarlar, ~30 sn'de bir. Bir seçenek BİR ÖNCEKİ okumaya göre (~30 sn) ≥%5 düştüyse "düştü" (03.12: aynı anda).
               Skor değişmemiş olmalı. DOĞAL DÜŞÜŞ SAYILMAZ: maç şu skorla biterse kazanacak seçenekler (Alt, öndeki takım, X, KG Yok...)
               gol olmadıkça zaten düşer -> dışarıda. Aynı okumada ≥3 seçenek birlikte düştüyse SİNYAL (maç başına 10 dk'da bir).
  MAÇ ÖNCESİ : önümüzdeki 12 saatte başlayacak maçlar sırayla taranır (her maç ~10-15 dk'da bir). Bir seçenek son 60 dk'daki en yüksek
               oranına göre ≥%5 düştüyse "düştü"; aynı taramada ≥3 seçenek düştüyse SİNYAL (maç başına 60 dk'da bir).
Sonuç: iddaa_skor (maç sonu + ilk yarı). Her düşen seçenek ayrı sonuçlanır; düştükten sonraki iddaa oranıyla 1 birim ROI.
  python3 iddaa_ani.py calis | rapor"""
import json, os, re, sqlite3, sys, threading, time, traceback
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
DB = os.path.join(KOK, "data", "iddaa_ani.db")
OZET = os.path.join(KOK, "data", "iddaa_ani.json")
TR = timezone(timedelta(hours=3))
ESIK = 0.05                     # düşüş
EN_AZ = 3                       # aynı anda en az kaç seçenek
C_PENCERE, C_ESZ, C_SOGUK, C_TUR = 120, 60, 600, 30          # canlı: tepe penceresi, eşzamanlılık, maç soğuması, tur sn
O_PENCERE, O_SOGUK, O_SAAT, O_ARA = 3600, 3600, 24, 0.6       # maç öncesi: tepe penceresi, soğuma, kaç saat ileri, istek arası sn

import requests
SI = requests.Session(); SI.headers.update({"User-Agent": "Mozilla/5.0"})
DETAY = "https://sportsbookv2.iddaa.com/sportsbook/event/{}"
_last = {"canli": {}, "onu": {}}


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS sinyal (id INTEGER PRIMARY KEY AUTOINCREMENT, tur TEXT, iid INTEGER, mac TEXT, lig TEXT, t INTEGER,
                 dk REAL, g1 INTEGER, g2 INTEGER, n INTEGER, h INTEGER, a INTEGER, ih INTEGER, ia INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS dusen (sid INTEGER, st TEXT, sov TEXT, pazar TEXT, sec TEXT, once REAL, oran REAL, dus REAL, kaz INTEGER)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_dusen ON dusen(sid)")
    # 04.12: kendi canlı skor takibi — iddaa_skor'da olmayan maçlar (küçük ligler) için yedek sonuç kaynağı
    c.execute("""CREATE TABLE IF NOT EXISTS takip (iid INTEGER PRIMARY KEY, g1 INTEGER, g2 INTEGER, ih INTEGER, ia INTEGER, dk REAL,
                 son_t INTEGER, bitti INTEGER DEFAULT 0)""")
    # 04.12 kullanıcı: TERS kupon — düşen seçeneğin TERSİ (Üst düştü -> Alt, KG Var -> Yok, MS 1 -> ÇŞ X2) o anki iddaa oranıyla 50 ₺ sanal
    c.execute("""CREATE TABLE IF NOT EXISTS ters (sid INTEGER, tur TEXT, t INTEGER, st TEXT, sov TEXT, sec TEXT, pazar TEXT, kaynak TEXT,
                 oran REAL, tutar REAL, kaz INTEGER)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_ters ON ters(sid)")
    if "bas" not in [r[1] for r in c.execute("PRAGMA table_info(sinyal)")]:          # 03.12 kullanıcı: maçın başlama zamanı (sinyal anında kalan süre)
        c.execute("ALTER TABLE sinyal ADD COLUMN bas INTEGER")
    return c


# ---------------------------------------------------------------- pazarlar
def _ms(a, b):
    return "1" if a > b else "0" if a == b else "2"


def _sk(x):
    m = re.match(r"^\s*(\d+)\s*[:\-]\s*(\d+)\s*$", str(x))
    return (int(m.group(1)), int(m.group(2))) if m else None


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _au(top, L, n):
    return None if L is None or abs(top - L) < 1e-9 else (top > L) == (n == "Üst") if n in ("Alt", "Üst") else None


def _iki(n):
    z = [s.strip() for s in str(n).split(" ve ")]
    return z if len(z) == 2 else (None, None)


# maç öncesi pazar kodları (03.12 iddaa çıktısından). f(ih, ia, h, a, L, n) -> True/False/None (None = bilinmiyor/geçersiz)
ONU = {
    "1": ("MS", lambda ih, ia, h, a, L, n: _ms(h, a) == n if n in "102" else None),
    "88": ("İY", lambda ih, ia, h, a, L, n: _ms(ih, ia) == n if n in "102" else None),
    "36": ("2Y", lambda ih, ia, h, a, L, n: _ms(h - ih, a - ia) == n if n in "102" else None),
    "92": ("Çifte Şans", lambda ih, ia, h, a, L, n: _ms(h, a) in _iki(n) if None not in _iki(n) else None),
    "77": ("İY Çifte Şans", lambda ih, ia, h, a, L, n: _ms(ih, ia) in _iki(n) if None not in _iki(n) else None),
    "101": ("Alt/Üst", lambda ih, ia, h, a, L, n: _au(h + a, L, n)),
    "60": ("İY Alt/Üst", lambda ih, ia, h, a, L, n: _au(ih + ia, L, n)),
    "603": ("Ev Alt/Üst", lambda ih, ia, h, a, L, n: _au(h, L, n)),
    "604": ("Dep Alt/Üst", lambda ih, ia, h, a, L, n: _au(a, L, n)),
    "722": ("İY Ev Alt/Üst", lambda ih, ia, h, a, L, n: _au(ih, L, n)),
    "723": ("İY Dep Alt/Üst", lambda ih, ia, h, a, L, n: _au(ia, L, n)),
    "89": ("KG", lambda ih, ia, h, a, L, n: (h > 0 and a > 0) == (n == "Var") if n in ("Var", "Yok") else None),
    "720": ("İY KG", lambda ih, ia, h, a, L, n: (ih > 0 and ia > 0) == (n == "Var") if n in ("Var", "Yok") else None),
    "821": ("2Y KG", lambda ih, ia, h, a, L, n: (h - ih > 0 and a - ia > 0) == (n == "Var") if n in ("Var", "Yok") else None),
    "91": ("Tek/Çift", lambda ih, ia, h, a, L, n: ((h + a) % 2 == 1) == (n == "Tek") if n in ("Tek", "Çift") else None),
    "719": ("İY Tek/Çift", lambda ih, ia, h, a, L, n: ((ih + ia) % 2 == 1) == (n == "Tek") if n in ("Tek", "Çift") else None),
    "90": ("İY/MS", lambda ih, ia, h, a, L, n: (lambda z: _ms(ih, ia) == z[0] and _ms(h, a) == z[1] if len(z) == 2 else None)(str(n).split("/"))),
    "86": ("Skor", lambda ih, ia, h, a, L, n: (h, a) == _sk(n) if _sk(n) else None),
    "717": ("İY Skor", lambda ih, ia, h, a, L, n: (ih, ia) == _sk(n) if _sk(n) else None),
    "718": ("İY+MS Skor", lambda ih, ia, h, a, L, n: (lambda z: (ih, ia) == _sk(z[0]) and (h, a) == _sk(z[1])
                                                     if len(z) == 2 and _sk(z[0]) and _sk(z[1]) else None)(str(n).split())),
    "4": ("Toplam Gol", lambda ih, ia, h, a, L, n: (lambda m: (int(m.group(1)) <= h + a <= int(m.group(2) or 99)) if m else None)(
        re.match(r"^(\d+)(?:-(\d+))?\+? gol$", str(n)))),
    "7": ("MS+A/Ü", lambda ih, ia, h, a, L, n: (lambda z: _ms(h, a) == z[0] and _au(h + a, L, z[1]) if z[0] in ("1", "0", "2") else None)(_iki(n))),
    "724": ("İY MS+A/Ü", lambda ih, ia, h, a, L, n: (lambda z: _ms(ih, ia) == z[0] and _au(ih + ia, L, z[1]) if z[0] in ("1", "0", "2") else None)(_iki(n))),
    "700": ("A/Ü+KG", lambda ih, ia, h, a, L, n: (lambda z: _au(h + a, L, z[0]) and ((h > 0 and a > 0) == (z[1] == "Var"))
                                                  if z[1] in ("Var", "Yok") else None)(_iki(n))),
    "698": ("MS+KG", lambda ih, ia, h, a, L, n: (lambda z: _ms(h, a) == z[0] and ((h > 0 and a > 0) == (z[1] == "Var"))
                                                if z[0] in ("1", "0", "2") and z[1] in ("Var", "Yok") else None)(_iki(n))),
    "100": ("Handikaplı MS", lambda ih, ia, h, a, L, n: _ms(h + L, a) == n if L is not None and n in "102" else None),
    "11": ("Kazanma Farkı", lambda ih, ia, h, a, L, n: (h == a) if str(n) == "0" else (lambda m: (
        ((h - a) * (1 if m.group(1) == "Ev" else -1) >= int(m.group(2))) if m.group(3) else ((h - a) * (1 if m.group(1) == "Ev" else -1) == int(m.group(2))))
        if m else None)(re.match(r"^(Ev|Dep) (\d)(\+?)$", str(n)))),
}
# canlı pazar kodları (03.12 iddaa çıktısı, canlı maç). Sadece bilinenler: doğal düşüş kontrolü bunlarla yapılabiliyor.
CANLI = {
    "4": ("MS", ONU["1"][1]),
    "14": ("Alt/Üst", ONU["101"][1]),
    "131": ("KG", ONU["89"][1]),
    "136": ("Tek/Çift", ONU["91"][1]),
    # "12" Handikaplı MS çıkarıldı (03.12 kullanıcı): handikabın hangi takıma verildiği doğrulanmadı
}


_MK = {"t": 0, "v": {}}
_AD_ALAN = ("n", "name", "mn", "marketName", "dn", "displayName", "title", "t")


def _mk_yuru(o, out, ust=None):
    """get_market_config içinde st -> ad (yapıyı bilmeden: st/i/id alanı + ad alanı olan sözlükler; ya da st anahtarlı sözlük)"""
    if isinstance(o, dict):
        ad = next((o[k] for k in _AD_ALAN if isinstance(o.get(k), str) and len(o[k]) > 1), None)
        kod = next((o[k] for k in ("st", "mst", "subType", "i", "id") if isinstance(o.get(k), (int, str)) and str(o.get(k)).isdigit()), None)
        if kod is None and ust is not None and str(ust).isdigit():
            kod = ust
        if ad and kod is not None:
            out.setdefault(str(kod), ad)
        for k, v in o.items():
            _mk_yuru(v, out, k)
    elif isinstance(o, list):
        for v in o:
            _mk_yuru(v, out)


def pazar_cfg(st):
    """iddaa get_market_config: data.m = {"<t>_<st>": {"n": ad, ...}} (03.12 çıktısı; t=2 maç öncesi futbol pazarları)"""
    if not _MK["v"] or time.time() - _MK["t"] > 12 * 3600:
        try:
            H = {"origin": "https://www.iddaa.com", "referer": "https://www.iddaa.com/", "platform": "web"}
            d = SI.get("https://sportsbookv2.iddaa.com/sportsbook/get_market_config", headers=H, timeout=20).json()
            M = (d.get("data", d) or {}).get("m") or {}
            v = {k: x.get("n").replace(" {0}", "").replace("{0}", "").strip() for k, x in M.items() if isinstance(x, dict) and x.get("n")}
            if v:
                _MK["v"], _MK["t"] = v, time.time()
        except Exception:
            pass
    return _MK["v"].get(f"2_{st}") or _MK["v"].get(f"1_{st}")


def _haric(ad):
    return _oyuncu(ad)


def _oyuncu(ad):
    """04.12 kullanıcı: oyuncu pazarları (Oyuncu Gol Atar, Oyuncu Şut ...) sinyale girmez, listede görünmez"""
    a = str(ad or "").strip().lower()
    return a.startswith("oyuncu") or "skor" in a          # 04.12 kullanıcı: skor pazarları da (Skor, İY Skor, İY+MS Skor) çıkar


def pazar_ad(tur, st):
    k = (CANLI if tur == "canli" else ONU).get(str(st))
    return k[0] if k else (pazar_cfg(st) or f"st{st}")


def sonuc_hesap(tur, st, sov, sec, ih, ia, h, a):
    f = (CANLI if tur == "canli" else ONU).get(str(st))
    if not f or None in (h, a):
        return None
    if ih is None and str(st) in ("88", "36", "77", "60", "722", "723", "720", "821", "719", "90", "717", "718", "724"):
        return None
    try:
        r = f[1](ih or 0, ia or 0, h, a, _f(sov), str(sec).strip())
        return None if r is None else bool(r)
    except Exception:
        return None


def oranlar(d):
    """etkinlik detayı -> {(st, sov, seçenek): oran} (yalnız açık pazarlar)"""
    O = {}
    for m in d.get("m", []) or []:
        if m.get("s") != 1:
            continue
        for o in m.get("o", []) or []:
            v = _f(o.get("odd"))
            if v and v > 1:
                O[(str(m.get("st")), str(m.get("sov")) if m.get("sov") is not None else "", str(o.get("n")).strip())] = v
    return O


def _skor(d):
    sc = d.get("sc") or {}
    try:
        return int((sc.get("ht") or {}).get("c") or 0), int((sc.get("at") or {}).get("c") or 0), float(_f(sc.get("min")) or 0), bool(sc)
    except Exception:
        return 0, 0, 0.0, False


def _events():
    import ucuz_bot as U
    b = U.B()
    return b.s.get(b.EVENTS, timeout=20).json().get("data", {}).get("events", [])


NORMAL = "https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=0&version=0"     # 03.12: maç öncesi TAM bülten (mac_onu.py ile aynı)


def _events_onu():
    try:
        E = SI.get(NORMAL, timeout=25).json().get("data", {}).get("events", [])
        if E:
            return E
    except Exception:
        pass
    return _events()


_LIG = {"t": 0, "v": {}}


def lig_ad(ci):
    """iddaa lig no (ci) -> lig adı (sportsbook/competitions, 6 saatte bir)"""
    if not ci:
        return ""
    if not _LIG["v"] or time.time() - _LIG["t"] > 6 * 3600:
        try:
            d = SI.get("https://sportsbookv2.iddaa.com/sportsbook/competitions", timeout=20).json()
            L = d.get("data") if isinstance(d, dict) else d
            v = {x["i"]: x.get("n") or x.get("sn") for x in (L or []) if isinstance(x, dict) and "i" in x}
            if v:
                _LIG["v"], _LIG["t"] = v, time.time()
        except Exception:
            pass
    return _LIG["v"].get(ci) or ""


def lig_doldur(c):
    """ligi boş eski sinyaller: iddaa maç detayından ci -> ad"""
    for sid, iid in c.execute("SELECT id, iid FROM sinyal WHERE lig IS NULL OR lig = '' LIMIT 30").fetchall():
        try:
            d = SI.get(DETAY.format(iid), timeout=10).json().get("data") or {}
            d = (d.get("events") or [d])[0] if isinstance(d, dict) and d.get("events") else d
            ad = lig_ad((d or {}).get("ci"))
        except Exception:
            ad = ""
        if ad:
            c.execute("UPDATE sinyal SET lig=? WHERE id=?", (ad, sid))
    c.commit()


def _bas(e):
    d = e.get("d") or 0
    return d / 1000 if d > 1e12 else d


TERS_TUTAR, TERS_MIN = 50.0, 1.15
# 04.12 kullanıcı: kademeli tutar — her tür (canlı / maç öncesi) ayrı 5000 ₺ sanal kasa. Kupon en az 50 ₺.
# Kuponun grupları (canlı dk bandı, pazar, oran bandı) içinde 30+ kuponu bitmiş olanlar "kanıtlı" sayılır; hepsinin birim ROI'si
# pozitifse yarım Kelly (p = 1/oran × grubun gerçek/ima katsayısı, 20 kupon ağırlıkla 1'e çekilir), en çok 300 ₺. Biri bile
# eksideyse ya da kanıtlı grup yoksa 50 ₺.
TERS_KASA, TERS_MAX, TERS_KANIT, TERS_CEK = 5000.0, 300.0, 30, 20
_DK_BANT = ((0, 46, "0–45. dk"), (46, 76, "46–75. dk"), (76, 200, "76+. dk"))
_OR_BANT = ((1, 1.5, "oran <1.50"), (1.5, 2, "1.50–2"), (2, 3, "2–3"), (3, 999, "3+"))


def _bant(B, x):
    return next((ad for a_, b_, ad in B if x is not None and a_ <= x < b_), None)


def ters_kasa(c, tur):
    R = c.execute("SELECT tutar, oran, kaz FROM ters WHERE tur=?", (tur,)).fetchall()
    net = sum(t * (o - 1) if k else -t for t, o, k in R if k is not None)
    acik = sum(t for t, o, k in R if k is None)
    return {"kasa0": TERS_KASA, "bakiye": round(TERS_KASA + net), "acik": round(acik), "serbest": round(TERS_KASA + net - acik)}


def ters_tutar(c, tur, pazar, oran, dk):
    """kademeli tutar + hangi gruba göre büyüdüğü"""
    R = c.execute("SELECT t.pazar, t.oran, t.kaz, s.dk FROM ters t JOIN sinyal s ON s.id=t.sid WHERE t.tur=? AND t.kaz IS NOT NULL",
                  (tur,)).fetchall()
    gr = [("pazar", pazar, [(o, k) for p, o, k, d in R if p == pazar]),
          ("oran", _bant(_OR_BANT, oran), [(o, k) for p, o, k, d in R if _bant(_OR_BANT, o) == _bant(_OR_BANT, oran)])]
    if tur == "canli" and dk is not None:
        gr.append(("dk", _bant(_DK_BANT, dk), [(o, k) for p, o, k, d in R if _bant(_DK_BANT, d) == _bant(_DK_BANT, dk)]))
    kanit = []
    for tip, ad, X in gr:
        if len(X) >= TERS_KANIT:
            roi = sum((o - 1) if k else -1 for o, k in X) / len(X)
            if roi <= 0:
                return TERS_TUTAR, None
            w = sum(k for o, k in X); ima = sum(1 / o for o, k in X) / len(X)
            # grubun "oranın üstünde tutma" katsayısı (gerçek isabet / ima), 20 kupon ağırlıkla 1'e çekilir — farklı oranlara taşınabilir
            kanit.append(((w + TERS_CEK * ima) / ((len(X) + TERS_CEK) * ima), ad))
    if not kanit:
        return TERS_TUTAR, None
    kat, ad = min(kanit)                                 # en temkinli grup
    p = min(0.95, kat / oran)
    f = (p * oran - 1) / (oran - 1) / 2 if oran > 1 else 0
    if f <= 0:
        return TERS_TUTAR, None
    t = round(ters_kasa(c, tur)["serbest"] * f / 10) * 10
    return float(min(TERS_MAX, max(TERS_TUTAR, t))), ad
_IKILI = {"Alt": "Üst", "Üst": "Alt", "Var": "Yok", "Yok": "Var", "Tek": "Çift", "Çift": "Tek"}
_IKILI_ST = {"canli": {"14", "131", "136"},
             "onu": {"101", "60", "603", "604", "722", "723", "89", "720", "821", "91", "719"}}
_MS_CS = {"1": "92", "88": "77"}                    # maç öncesi: MS / İY düştü -> karşı çifte şans


def ters_bul(tur, D, O):
    """D: {(st, sov, seçenek): (önce, şimdi)} -> her pazar (st) için en çok düşen seçeneğin TERSİ: [(st, sov, seçenek, oran, kaynak)]"""
    en = {}
    for (st, sov, n), (o, v) in D.items():
        d = (o - v) / o
        if st not in en or d > en[st][1]:
            en[st] = ((st, sov, n, o, v), d)
    out = []
    for st, ((_, sov, n, o, v), d) in en.items():
        k = None
        if st in _IKILI_ST[tur] and n in _IKILI:
            k = (st, sov, _IKILI[n])
        elif tur == "onu" and st in _MS_CS and n in ("1", "0", "2"):
            hedef = {"1", "0", "2"} - {n}
            k = next((x for x in O if x[0] == _MS_CS[st] and set(_iki(x[2])) == hedef), None)
        if not k or k not in O or O[k] < TERS_MIN:
            continue
        out.append((k[0], k[1], k[2], O[k], f"{pazar_ad(tur, st)} {sov + ' ' if sov else ''}{n} {o:g}→{v:g} (-%{round(100 * d)})"))
    return out


def _yaz(c, tur, e, dk, g1, g2, D, O=None):
    mac = f"{e.get('hn')} - {e.get('an')}"
    cur = c.execute("INSERT INTO sinyal (tur, iid, mac, lig, t, dk, g1, g2, n, bas) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (tur, e["i"], mac, lig_ad(e.get("ci")), int(time.time()), dk, g1, g2, len(D), int(_bas(e)) if _bas(e) else None))
    sid = cur.lastrowid
    for (st, sov, n), (once, oran) in D.items():
        c.execute("INSERT INTO dusen (sid, st, sov, pazar, sec, once, oran, dus) VALUES (?,?,?,?,?,?,?,?)",
                  (sid, st, sov, pazar_ad(tur, st), n, once, oran, round(1 - oran / once, 4)))
    try:
        for st, sov, n, o, kay in ters_bul(tur, {k: v for k, v in D.items() if not _haric(pazar_ad(tur, k[0]))}, O or {}):
            tt, grup = ters_tutar(c, tur, pazar_ad(tur, st), o, dk)
            if grup:
                kay += f" · büyüdü: {grup}"
            c.execute("INSERT INTO ters (sid, tur, t, st, sov, sec, pazar, kaynak, oran, tutar) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (sid, tur, int(time.time()), st, sov, n, pazar_ad(tur, st), kay, o, tt))
    except Exception as ex:
        log("HATA ters", type(ex).__name__, str(ex)[:150])
    c.commit()
    log(f"⚡ {'CANLI' if tur == 'canli' else 'MAÇ ÖNCESİ'} {mac}{f' {dk:.0f} dk {g1}-{g2}' if tur == 'canli' else ''} · {len(D)} seçenek düştü: "
        + ", ".join(f"{pazar_ad(tur, st)} {sov + ' ' if sov else ''}{n} {o:g}->{r:g}" for (st, sov, n), (o, r) in list(D.items())[:6]))


# ---------------------------------------------------------------- CANLI
_CH = {}          # iid -> {anahtar: [(t, oran, skor)]}
_CS = {}          # iid -> son sinyal t


def canli_tur(c):
    E = [e for e in _events() if e.get("il")]
    now = time.time()
    n_mac = n_sin = 0
    for e in E:
        if _bas(e) and _bas(e) > now + 120:
            continue
        try:
            d = SI.get(DETAY.format(e["i"]), timeout=10).json().get("data") or {}
        except Exception:
            continue
        g1, g2, dk, var = _skor(d)
        if not var:
            continue
        n_mac += 1
        try:                                   # skor takibi: ilk yarı skoru = 46. dk'ya kadar son görülen skor
            r0 = c.execute("SELECT ih, ia FROM takip WHERE iid=?", (e["i"],)).fetchone()
            ih, ia = (g1, g2) if dk and dk <= 46 else (r0 if r0 and r0[0] is not None else (None, None))
            c.execute("INSERT OR REPLACE INTO takip (iid, g1, g2, ih, ia, dk, son_t, bitti) VALUES (?,?,?,?,?,?,?,0)",
                      (e["i"], g1, g2, ih, ia, dk, int(now)))
        except Exception:
            pass
        sk = (g1, g2)
        H = _CH.setdefault(e["i"], {})
        O = oranlar(d)
        D = {}
        for k, v in O.items():
            st, sov, n = k
            if st not in CANLI:
                continue
            h_ = [x for x in H.get(k, []) if now - x[0] <= C_PENCERE and x[2] == sk]
            h_.append((now, v, sk)); H[k] = h_
            if len(h_) < 2:
                continue
            if sonuc_hesap("canli", st, sov, n, None, None, g1, g2):          # şu skorla bitse kazanır -> doğal düşer, sayılmaz
                continue
            onc = h_[-2][1]                                       # 03.12 kullanıcı: AYNI ANDA — düşüş bu turda (bir önceki okumaya göre) olmalı
            if (onc - v) / onc >= ESIK:
                D[k] = (onc, v)
        for k in [k for k in H if k not in O]:
            del H[k]
        if len(D) >= EN_AZ and now - _CS.get(e["i"], 0) > C_SOGUK:
            _CS[e["i"]] = now
            _yaz(c, "canli", e, dk, g1, g2, D, O); n_sin += 1
        time.sleep(0.12)
    for i in [i for i in _CH if i not in {e["i"] for e in E}]:
        _CH.pop(i, None)
    # canlı listeden düşen ve son görüldüğünde 80+. dakikada olan maç = bitti (son görülen skor). 80'den önce düşen = belirsiz, yazılmaz.
    canli_id = {e["i"] for e in E}
    for iid, dk_, son_t in c.execute("SELECT iid, dk, son_t FROM takip WHERE bitti=0").fetchall():
        if iid not in canli_id and now - son_t > 120:
            c.execute("UPDATE takip SET bitti=? WHERE iid=?", (1 if (dk_ or 0) >= 80 else -1, iid))
    c.commit()
    _last["canli"] = {"at": int(now), "mac": n_mac, "yeni": n_sin}
    return n_mac, n_sin


# ---------------------------------------------------------------- MAÇ ÖNCESİ
_OH = {}          # iid -> {anahtar: [(t, oran)]}
_OS = {}


def onu_tur(c):
    """bir tam geçiş: önümüzdeki O_SAAT saatte başlayacak bütün maçlar (sıra ile)"""
    now = time.time()
    E = [e for e in _events_onu() if now + 120 < _bas(e) < now + O_SAAT * 3600]
    n_mac = n_sin = 0
    for e in sorted(E, key=_bas):
        try:
            d = SI.get(DETAY.format(e["i"]), timeout=10).json().get("data") or {}
        except Exception:
            continue
        t = time.time()
        if _bas(e) <= t + 60:
            continue
        n_mac += 1
        H = _OH.setdefault(e["i"], {})
        O = oranlar(d)
        D = {}
        for k, v in O.items():
            if _oyuncu(pazar_ad("onu", k[0])):
                continue
            h_ = [x for x in H.get(k, []) if t - x[0] <= O_PENCERE]
            if h_:
                onc = h_[-1][1]                                        # 03.12 kullanıcı: AYNI ANDA — bir önceki taramaya göre bu taramada ≥%5 düştü
                if (onc - v) / onc >= ESIK:
                    D[k] = (onc, v)
            h_.append((t, v)); H[k] = h_
        if len(D) >= EN_AZ and t - _OS.get(e["i"], 0) > O_SOGUK:
            _OS[e["i"]] = t
            _yaz(c, "onu", e, None, None, None, D, O); n_sin += 1
        time.sleep(O_ARA)
    canli_ids = {e["i"] for e in E}
    for i in [i for i in _OH if i not in canli_ids]:
        _OH.pop(i, None)
    _last["onu"] = {"at": int(now), "mac": n_mac, "yeni": n_sin, "gecis_sn": int(time.time() - now)}
    return n_mac, n_sin


# ---------------------------------------------------------------- sonuç + özet
# ---------------------------------------------------------------- Goaloo sonuç yedeği (04.12 kullanıcı)
GL_RE = re.compile(r"\[(\d{6,}),[^\[\]]*?'((?:[^'\\]|\\.)*)','((?:[^'\\]|\\.)*)','(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)','(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)',(-?\d+),(-?\d+),(-?\d+),(-?\d*),(-?\d*)")
_GL = {"t": 0, "L": []}
_GURL = ("https://live.goaloo.live/gf/data/bf_us.js", "https://www.goaloo.com/gf/data/bf_us.js")
_STOP = {"fc", "sc", "cf", "cd", "ac", "fk", "nk", "afc", "club", "ud", "sd", "if", "bk", "sk", "the", "de", "al", "el", "united", "city", "w", "women", "u21", "u23", "u19"}


def _norm(x):
    import unicodedata
    x = unicodedata.normalize("NFKD", re.sub(r"<[^>]+>|\\", "", str(x))).encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z0-9]+", x) if len(w) > 1 and w not in _STOP}


_EK = {"u16", "u17", "u18", "u19", "u20", "u21", "u22", "u23", "women", "w", "ii", "b", "res", "reserves", "reserve", "youth", "fem", "femenino", "feminine", "kadin"}


def _ek(x):
    """takım adındaki altyapı / kadın / rezerv işaretleri (05.12: 'Konyaspor U19' A takımıyla eşleşmesin)"""
    import unicodedata
    x = unicodedata.normalize("NFKD", re.sub(r"<[^>]+>|\\", "", str(x))).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"\(w\)", " women ", x)
    W = re.findall(r"[a-z0-9]+", x)
    # 'b' / 'w' / 'ii' sadece SON kelimeyse işaret ('B. Monchengladbach' ya da 'W. Bremen' A takımı sayılsın)
    es = {"w": "women", "fem": "women", "femenino": "women", "feminine": "women", "kadin": "women", "reserves": "res", "reserve": "res"}
    return {es.get(w, w) for i, w in enumerate(W) if w in _EK and (w not in ("b", "w", "ii") or i == len(W) - 1)}


def _ek2(x):
    """09.12 kullanıcı: U21 / U19 / kadın / rezerv A takımıyla ve birbiriyle KARIŞMASIN — yazımlar tek biçim
    (U-19 = U19, (K) / Kadın / Bayan = women, Gençler / Youth = youth, II / B / Res / Jong = rezerv)"""
    x = re.sub(r"<[^>]+>|\\", "", str(x))
    x = re.sub(r"(?i)\bu[\s\-_]?(\d{2})\b", r" u\1 ", x)
    x = re.sub(r"(?i)\((k|w|f|bayan|kad[ıi]n)\)|\b(kad[ıi]n|bayan|ladies|femin\w*|women|frauen|dames)\b", " women ", x)
    x = re.sub(r"(?i)\b(yth|youth|gen[çc]ler|gen[çc]|jun\w*|juvenil\w*|primavera)\b", " youth ", x)
    x = re.sub(r"(?i)\b(res|reserves?|rezerv|amat\w*|am)\b\.?|^\s*jong\b", " res ", x)
    x = re.sub(r"(?i)\b(ii|b)\s*$", " res ", x.strip())
    return {"res" if z in ("ii", "b") else z for z in _ek(x)}


# 09.12 kullanıcı: tek başına eşleşme için yetmeyen genel kelimeler ('Bristol Rovers' 'Blackburn Rovers' ile eşleşmesin)
GENEL = {"real", "sporting", "atletico", "athletic", "athletico", "inter", "dinamo", "dynamo", "racing", "union", "deportivo", "olympic",
         "olimpia", "rovers", "town", "wanderers", "county", "albion", "rangers", "sport", "clube", "saint", "st", "san", "santa", "sv", "tsv",
         "vfb", "vfl", "spvgg", "us", "as", "ss", "ca", "cs", "csd", "ad", "hapoel", "maccabi", "beitar", "fortuna", "borussia", "eintracht",
         "stade", "olympique", "estudiantes", "independiente", "universidad", "nacional", "central", "juventud", "academia", "akademi", "spor"}


def goaloo_liste():
    """Goaloo canlı skor listesi (bugün + biten): [(ev_tok, dep_tok, bas_utc_ts, durum, h, a, ih, ia)] — 60 sn önbellek"""
    if time.time() - _GL["t"] < 60 and _GL["L"]:
        return _GL["L"]
    for u in _GURL:
        try:
            t = SI.get(u, headers={"Referer": u.rsplit("/gf/", 1)[0] + "/"}, timeout=15).text
            L = []
            for no, ev, dep, bas, yari, durum, h, a, ih, ia in GL_RE.findall(t):
                try:
                    bt = datetime.strptime(bas, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
                except Exception:
                    continue
                L.append((_norm(ev), _norm(dep), bt, int(durum), int(h), int(a), int(ih) if ih not in ("",) else None, int(ia) if ia not in ("",) else None,
                          _ek2(ev) | _ek2(dep)))
            if len(L) > 20:
                _GL.update(t=time.time(), L=L)
                return L
        except Exception:
            continue
    return _GL["L"]


def goaloo_sonuc(mac, bas):
    """iddaa 'Ev - Dep' + başlama (ts, yoksa None) -> (h, a, ih, ia) yalnız Goaloo'da BİTMİŞ (durum -1) ve iki takım adı da eşleşirse"""
    try:
        ev, dep = mac.split(" - ", 1)
    except ValueError:
        return None
    e, d = _norm(ev), _norm(dep)
    if not e or not d:
        return None
    ek = _ek2(ev) | _ek2(dep)
    aday = []
    for ge, gd, bt, du, h, a, ih, ia, gek in goaloo_liste():
        if not ((e & ge) - GENEL) or not ((d & gd) - GENEL) or gek != ek:   # 09.12: genel kelime yetmez · U19/U21/kadın/rezerv ayrı
            continue
        if bas and abs(bt - bas) > 90 * 60:                     # 05.12: ±3 sa yerine ±90 dk (aynı gün altyapı maçı)
            continue
        if du != -1:
            return None                                         # aynı maç Goaloo'da var ama bitmemiş -> sonuç yok

        aday.append((len(e & ge) + len(d & gd), (h, a, ih, ia)))
    if len(aday) == 1 or (len(aday) > 1 and sorted(aday)[-1][0] > sorted(aday)[-2][0]):
        return max(aday)[1]
    return None


def sonuclandir(c):
    import iddaa_skor
    for sid, tur, iid, mac, bas in c.execute("SELECT id, tur, iid, mac, bas FROM sinyal WHERE h IS NULL AND t <= ?", (int(time.time()),)).fetchall():
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        if not r or r[0] is None:                                   # 04.12: iddaa_skor'da yoksa Goaloo (bitmiş + iki takım adı eşleşmeli)
            try:
                r = goaloo_sonuc(mac, bas)
            except Exception:
                r = None
        if not r or r[0] is None:                                   # 04.12: o da yoksa kendi canlı takibimiz
            t_ = c.execute("SELECT g1, g2, ih, ia FROM takip WHERE iid=? AND bitti=1", (iid,)).fetchone()
            r = t_ if t_ else None
        if not r or r[0] is None:
            continue
        h, a, ih, ia = r
        c.execute("UPDATE sinyal SET h=?, a=?, ih=?, ia=? WHERE id=?", (h, a, ih, ia, sid))
        for rid, st, sov, sec in c.execute("SELECT rowid, st, sov, sec FROM dusen WHERE sid=?", (sid,)).fetchall():
            k = sonuc_hesap(tur, st, sov, sec, ih, ia, h, a)
            c.execute("UPDATE dusen SET kaz=? WHERE rowid=?", (None if k is None else int(k), rid))
        for rid, st, sov, sec in c.execute("SELECT rowid, st, sov, sec FROM ters WHERE sid=?", (sid,)).fetchall():
            k = sonuc_hesap(tur, st, sov, sec, ih, ia, h, a)
            c.execute("UPDATE ters SET kaz=? WHERE rowid=?", (None if k is None else int(k), rid))
    c.commit()


def _kz(R):
    """R: [(oran, kaz)] -> {n, tut, roi, o, beklenen, gercek}"""
    R = [x for x in R if x[1] is not None]
    if not R:
        return {"n": 0}
    n = len(R); w = sum(x[1] for x in R)
    net = sum((o - 1) if k else -1 for o, k in R)
    return {"n": n, "tut": w, "roi": round(100 * net / n), "o": round(sum(o for o, _ in R) / n, 2),
            "beklenen": round(100 * sum(1 / o for o, _ in R) / n), "gercek": round(100 * w / n)}


def _tkz(R):
    """ters kupon özeti: R = [(oran, tutar, kaz)] (kaz None = açık)"""
    B = [x for x in R if x[2] is not None]
    yat = sum(t for _, t, _ in B)
    net = sum(t * (o - 1) if k else -t for o, t, k in B)
    w = sum(1 for _, _, k in B if k)
    return {"n": len(R), "acik": len(R) - len(B), "biten": len(B), "tut": w, "yat": round(yat), "net": round(net),
            "roi": round(100 * net / yat) if yat else None, "gercek": round(100 * w / len(B)) if B else None,
            "beklenen": round(100 * sum(1 / o for o, _, _ in B) / len(B)) if B else None,
            "o": round(sum(o for o, _, _ in B) / len(B), 2) if B else None}


def ters_ozet(c, tur):
    T = c.execute("""SELECT t.sid, t.pazar, t.sec, t.sov, t.kaynak, t.oran, t.tutar, t.kaz, s.dk FROM ters t JOIN sinyal s ON s.id=t.sid
                     WHERE t.tur=? ORDER BY t.t DESC""", (tur,)).fetchall()
    Tm = {}
    for sid, pazar, sec, sov, kay, o, tt, k, dk in T:
        Tm.setdefault(sid, []).append({"pazar": pazar, "sec": sec, "sov": sov, "kaynak": kay, "oran": o, "tutar": tt, "kaz": k})
    R = lambda f: [(o, tt, k) for _, pz, _, _, _, o, tt, k, dk in T if f(pz, o, dk)]
    PZ = sorted({x[1] for x in T})
    oz = {"toplam": _tkz(R(lambda p, o, d: True)),
          "pazar": sorted([{"ad": p, **_tkz(R(lambda q, o, d, p=p: q == p))} for p in PZ], key=lambda z: -z["n"]),
          "oran": [{"ad": ad, **_tkz(R(lambda p, o, d, a_=a_, b_=b_: a_ <= o < b_))}
                   for a_, b_, ad in ((1, 1.5, "oran <1.50"), (1.5, 2, "1.50–2"), (2, 3, "2–3"), (3, 999, "3+"))]}
    if tur == "canli":
        oz["dk"] = [{"ad": ad, **_tkz(R(lambda p, o, d, a_=a_, b_=b_: d is not None and a_ <= d < b_))} for a_, b_, ad in _DK_BANT]
    oz["kasa"] = ters_kasa(c, tur)
    return oz, Tm


def ozet(c):
    out = {"at": int(time.time())}
    for tur in ("canli", "onu"):
        S = c.execute("SELECT id, iid, mac, lig, t, dk, g1, g2, n, h, a, ih, ia, bas FROM sinyal WHERE tur=? ORDER BY t DESC", (tur,)).fetchall()
        Dm = {}
        for sid, st, sov, pazar, sec, once, oran, dus, kaz in c.execute(
                "SELECT d.sid, d.st, d.sov, d.pazar, d.sec, d.once, d.oran, d.dus, d.kaz FROM dusen d JOIN sinyal s ON s.id=d.sid WHERE s.tur=?", (tur,)):
            if pazar.startswith("st") and pazar[2:].isdigit():
                pazar = pazar_cfg(st) or pazar                  # 03.12: bilinmeyen kod -> iddaa'nın pazar adı
            if _oyuncu(pazar):
                continue
            Dm.setdefault(sid, []).append({"st": st, "sov": sov, "pazar": pazar, "sec": sec, "once": once, "oran": oran, "dus": dus, "kaz": kaz})
        S = [s[:8] + (len(Dm.get(s[0], [])),) + s[9:] for s in S if len(Dm.get(s[0], [])) >= EN_AZ]     # oyuncu pazarları çıkınca <3 kalan eski sinyal gizlenir
        biten = [s for s in S if s[9] is not None]
        T = [(x["oran"], x["kaz"]) for s in biten for x in Dm.get(s[0], [])]
        satir = [("TOPLAM", T)]
        for a_, b_, ad in ((3, 3, "3 seçenek"), (4, 5, "4–5 seçenek"), (6, 999, "6+ seçenek")):
            satir.append((ad, [(x["oran"], x["kaz"]) for s in biten if a_ <= s[8] <= b_ for x in Dm.get(s[0], [])]))
        for a_, b_, ad in ((0, 0.08, "düşüş %5–8"), (0.08, 0.15, "%8–15"), (0.15, 9, "%15+")):
            satir.append((ad, [(x["oran"], x["kaz"]) for s in biten for x in Dm.get(s[0], []) if a_ <= (x["dus"] or 0) < b_]))
        for a_, b_, ad in ((1, 1.6, "oran <1.60"), (1.6, 2.5, "1.60–2.50"), (2.5, 5, "2.50–5"), (5, 999, "5+")):
            satir.append((ad, [(x["oran"], x["kaz"]) for s in biten for x in Dm.get(s[0], []) if a_ <= x["oran"] < b_]))
        if tur == "canli":
            for a_, b_, ad in ((0, 31, "0–30. dk"), (31, 61, "31–60. dk"), (61, 76, "61–75. dk"), (76, 200, "76+. dk")):
                satir.append((ad, [(x["oran"], x["kaz"]) for s in biten if s[5] is not None and a_ <= s[5] < b_ for x in Dm.get(s[0], [])]))
        PZ = {}
        for s in biten:
            for x in Dm.get(s[0], []):
                PZ.setdefault(x["pazar"], []).append((x["oran"], x["kaz"]))
        pazar = sorted(((k, _kz(v)) for k, v in PZ.items()), key=lambda z: -z[1].get("n", 0))
        L = []
        for s in S[:250]:
            sid, iid, mac, lig, t, dk, g1, g2, n, h, a, ih, ia, bas = s
            kal = None
            if bas and tur == "onu":
                z = max(0, bas - t); kal = (f"{z // 3600} sa " if z >= 3600 else "") + f"{z % 3600 // 60} dk {z % 60} sn"
            # 04.12: sonucu hiç bulunamayan ama çoktan bitmiş olması gereken sinyal -> "sonuç yok" (süren listesinden düşer)
            bitis = (bas + 3 * 3600) if bas else (t + max(0, 120 - (dk or 0)) * 60 + 3600 if tur == "canli" else None)
            gecti = h is None and bitis is not None and time.time() > bitis
            L.append({"mac": mac, "lig": lig, "t": datetime.fromtimestamp(t, TR).strftime("%d.%m %H:%M:%S"), "dk": None if dk is None else int(dk), "kalan": kal,
                      "sonucsuz": gecti,
                      "bas": datetime.fromtimestamp(bas, TR).strftime("%d.%m %H:%M") if bas else None, "bas_ts": bas,
                      "skor": None if g1 is None else f"{g1}-{g2}", "n": n, "son": None if h is None else f"{h}-{a}" + (f" (İY {ih}-{ia})" if ih is not None else ""),
                      "link": f"https://www.iddaa.com/program/futbol/mac-detay/2/{iid}/tum-oranlar",
                      "d": sorted(Dm.get(sid, []), key=lambda x: -(x["dus"] or 0))})
        try:
            toz, Tm = ters_ozet(c, tur)
        except Exception as ex:
            log("HATA ters özet", type(ex).__name__, str(ex)[:150]); toz, Tm = None, {}
        for x, s_ in zip(L, S[:250]):
            x["ters"] = Tm.get(s_[0], [])
        out[tur] = {"ters": toz, "n": len(S), "biten": len(biten), "tablo": [{"ad": ad, **_kz(R)} for ad, R in satir], "pazar": [{"ad": k, **v} for k, v in pazar[:25]],
                    "L": L, "durum": _last.get(tur) or {}}
    json.dump(out, open(OZET + ".tmp", "w"), ensure_ascii=False); os.replace(OZET + ".tmp", OZET)
    return out


def _dongu(ad, f):
    c = db()
    while True:
        t0 = time.time()
        try:
            a, b = f(c)
            if ad == "onu" or int(t0) % 300 < C_TUR:
                log(f"{ad}: {a} maç · yeni sinyal {b} · {time.time() - t0:.0f} sn")
        except Exception as ex:
            log("HATA", ad, type(ex).__name__, str(ex)[:200]); traceback.print_exc(); time.sleep(20)
        if ad == "canli":
            time.sleep(max(3, C_TUR - (time.time() - t0)))
        else:
            time.sleep(30)


def calis():
    log(f"⚡ iddaa ANİ başladı · aynı anda ≥{EN_AZ} seçenek ≥%{ESIK * 100:.0f} düşüş · canlı {C_TUR} sn · maç öncesi {O_SAAT} saat ileri · SANAL")
    threading.Thread(target=_dongu, args=("canli", canli_tur), daemon=True).start()
    threading.Thread(target=_dongu, args=("onu", onu_tur), daemon=True).start()
    c = db()
    while True:
        try:
            lig_doldur(c); sonuclandir(c); ozet(c)
        except Exception as ex:
            log("HATA özet", type(ex).__name__, str(ex)[:200])
        time.sleep(60)


def rapor():
    o = ozet(db())
    for tur, ad in (("canli", "CANLI"), ("onu", "MAÇ ÖNCESİ")):
        x = o[tur]
        print(f"\n== {ad} · sinyal {x['n']} · biten {x['biten']}  (her satır: düşen seçenekler, iddaa oranıyla 1 birim)")
        for r in x["tablo"]:
            if r.get("n"):
                print(f"   {r['ad']:14} {r['n']:4} seçenek · tuttu {r['tut']:4} (%{r['gercek']:3}, oranın ima ettiği %{r['beklenen']:3}) · ort {r['o']:5.2f} · ROI %{r['roi']:+4}")
        print("   -- pazara göre")
        for r in x["pazar"][:15]:
            if r.get("n"):
                print(f"   {r['ad']:16} {r['n']:4} · tuttu %{r['gercek']:3} (ima %{r['beklenen']:3}) · ort {r['o']:5.2f} · ROI %{r['roi']:+4}")


if __name__ == "__main__":
    (calis if (sys.argv[1:] or ["rapor"])[0] == "calis" else rapor)()
