"""UCUZ ORAN BOTU (28.11, kullanıcının kuponundan) — SANAL: bahis yapmaz. Kasa 2.000 TL, her kupon sabit 50 TL, sıfırdan başlar.
Sinyal: canlıda iddaa bir seçeneği Pinnacle adil fiyatının yarısından ucuz veriyor (r = iddaa oranı × Pinnacle ihtimali ≤ 0.50).
Oynanan (kullanıcının kuralı):
  · oynanan oran en az 1.25 (kullanıcı)
  · Üst L ucuz      -> Üst (L-2)  [ör. 4-1'de Ü7.5 ucuz -> Ü5.5]; ayrıca karşılaştırma için Üst (L-3) ayrı sanal kupon ('Ü-3')
                       hedef çizgi en az +1 gol gerektirmeli (skor golü + 0.5 altına inmez)
  · MS 2 ucuz       -> MS 1      · MS 1 ucuz -> MS 2      · MS X / Alt ucuz -> sadece gözlem
Kaynak: iddaa test_tum (son 2.5 dk) + 7M Pinnacle canlı 1X2 (_hda) ve Alt/Üst (_ou). Oynanacak oran iddaa canlı etkinlik sayfasından.
  calis : servis döngüsü (30 sn)     rapor : kasa + kuponlar
Çalıştır: cd /root/Volkano-Sinyal && python3 ucuz_bot.py rapor"""
import json, os, re, sqlite3, sys, time, traceback
from datetime import datetime, timedelta, timezone
import requests
KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
import pin_canli as PC

DB = os.path.join(KOK, "data", "ucuz_bot.db")
TT = "/root/iddaa-bot/test_tum.jsonl"
KASA0, TUTAR, ESIK, TUR_SN, DK_MAX = 2000.0, 50.0, 0.50, 30, 88
MIN_ORAN = 1.25      # 28.11 kullanıcı: 1.25 altına düşmeden
MS_AKTIF = False     # 28.11 kullanıcı: sadece Alt/Üst
KUPON_AKTIF = False  # 28.11 kullanıcı: sanal kupon yok, sadece liste (manuel oynar)
LISTE = os.path.join(KOK, "data", "ucuz_liste.json")      # SAHA /ucuz sayfası okur
_liste = {}
TR = timezone(timedelta(hours=3))
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.7msport.com/"})
SI = requests.Session(); SI.headers.update({"User-Agent": "Mozilla/5.0"})


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS kupon (key TEXT PRIMARY KEY, t INTEGER, iid INTEGER, mid INTEGER, mac TEXT, dk REAL, g1 INTEGER, g2 INTEGER,
                 sinyal TEXT, sinyal_oran REAL, pin_adil REAL, r REAL, tur TEXT, bahis TEXT, cizgi REAL, oran REAL, tutar REAL, h INTEGER, a INTEGER, kaz INTEGER,
                 o_adil REAL, o_r REAL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS iz (key TEXT PRIMARY KEY, t INTEGER, iid INTEGER, mac TEXT, dk REAL, g1 INTEGER, g2 INTEGER,
                 sinyal TEXT, cz REAL, oran REAL, adil REAL, r REAL, cizgiler TEXT, h INTEGER, a INTEGER)""")
    # 05.12 kullanıcı: ⏱ DEĞER BEKLE — 3+ Üst sinyalinden sonra 15 dk takip; skor+0.5 / skor+1.5 Üst iddaa oranı o dakikanın
    # başa baş oranının %10 üstüne çıkınca 50 ₺ sanal kupon (gol gelirse / 15 dk dolarsa / 80' sonrası takip biter)
    c.execute("""CREATE TABLE IF NOT EXISTS bekle (iid INTEGER, g1 INTEGER, g2 INTEGER, t0 INTEGER, dk0 REAL, mac TEXT, lig TEXT, mid INTEGER,
                 durum TEXT, neden TEXT, PRIMARY KEY (iid, g1, g2))""")
    c.execute("""CREATE TABLE IF NOT EXISTS bkupon (key TEXT PRIMARY KEY, iid INTEGER, t INTEGER, dk REAL, bekleme REAL, skor TEXT, tip TEXT,
                 cizgi REAL, oran REAL, esik REAL, tutar REAL, mac TEXT, lig TEXT, h INTEGER, a INTEGER, kaz INTEGER)""")
    for tb, k in (("bekle", "tur TEXT"), ("bekle", "dus REAL"), ("bkupon", "tur TEXT")):       # 05.12: sinyal türü (sert düşüş / normal)
        try:
            c.execute(f"ALTER TABLE {tb} ADD COLUMN {k}")
        except sqlite3.OperationalError:
            pass
    for k in ("mid INTEGER", "kirmizi INTEGER", "gol_sn INTEGER", "ters_oran REAL", "lig TEXT", "idd_dus REAL"):
        try:
            c.execute(f"ALTER TABLE iz ADD COLUMN {k}")
        except sqlite3.OperationalError:
            pass
    # 06.12 kullanıcı: 3+ Üst sinyalinde iddaa DAKİKA pazarları (10 dk aralık 0.5 Alt/Üst, 3. gol hangi aralıkta ...) kaydı — kupon yok, sadece ölçüm
    c.execute("""CREATE TABLE IF NOT EXISTS dakpazar (iid INTEGER, g1 INTEGER, g2 INTEGER, t INTEGER, dk REAL, sira INTEGER, mac TEXT, lig TEXT,
                 mid INTEGER, m TEXT, PRIMARY KEY (iid, g1, g2, t))""")
    c.execute("CREATE TABLE IF NOT EXISTS skor (iid INTEGER, t INTEGER, g1 INTEGER, g2 INTEGER)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_skor ON skor(iid, t)")
    c.execute("""CREATE TABLE IF NOT EXISTS gozlem (key TEXT PRIMARY KEY, t INTEGER, iid INTEGER, mac TEXT, dk REAL, g1 INTEGER, g2 INTEGER,
                 sinyal TEXT, sinyal_oran REAL, pin_adil REAL, r REAL, neden TEXT)""")
    return c


def _get(u, ses=S):
    try:
        return ses.get(u, timeout=12).text
    except Exception:
        return ""


_pc = {}


def pin(mid):
    t, v = _pc.get(mid, (0, None))
    if v and time.time() - t < 20:
        return v
    now = time.time()
    H = sorted([r for r in PC.coz(_get(PC.URL.format(mid, int(now * 1000)))) if r[0] == "PIN" and r[5] is not None], key=lambda r: r[1])
    O = []
    for blk in re.split(r"p\['\d+'\]\s*=\s*", _get(PC.OUURL.format(mid, int(now * 1000))))[1:]:
        if "'name':'Pinnacle Sports'" not in blk[:120]:
            continue
        for e in re.findall(r"\{([^{}]*'dt':[^{}]*)\}", blk):
            g = dict(re.findall(r"'(\w+)':'([^']*)'", e)); sk = re.findall(r"\d+", g.get("score", ""))
            try:
                if len(sk) >= 2:
                    O.append((PC.t8(g["dt"]), float(g["p3"]), float(g["p1"]), float(g["p2"]), int(sk[0]), int(sk[1])))
            except (KeyError, ValueError, TypeError):
                continue
    v = (H, sorted(o for o in O if o[0]))
    _pc[mid] = (time.time(), v)
    return v


def iddaa_oran(iid, st, sov, n):
    """iddaa canlı etkinlik sayfasından şu anki oran (pazar açık değilse None)"""
    try:
        d = SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{iid}", timeout=10).json().get("data") or {}
    except Exception:
        return None
    for m in d.get("m", []):
        if str(m.get("st")) != st or m.get("s") != 1:
            continue
        if sov is not None:
            try:
                if abs(float(m.get("sov")) - sov) > 1e-6:
                    continue
            except (TypeError, ValueError):
                continue
        for o in m.get("o", []):
            if str(o.get("n")).strip() == n:
                try:
                    v = float(o.get("odd"))
                    return v if v > 1 else None
                except (TypeError, ValueError):
                    return None
    return None


def iddaa_cizgiler(iid):
    """iddaa canlı sayfasındaki açık Alt/Üst (st 14) çizgileri {çizgi: (üst, alt)}"""
    try:
        d = SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{iid}", timeout=10).json().get("data") or {}
    except Exception:
        return {}
    out = {}
    for m in d.get("m", []):
        if str(m.get("st")) != "14" or m.get("s") != 1:
            continue
        try:
            L = float(m.get("sov"))
        except (TypeError, ValueError):
            continue
        o = {str(x.get("n")).strip(): x.get("odd") for x in m.get("o", [])}
        try:
            out[L] = (float(o.get("Üst") or 0) or None, float(o.get("Alt") or 0) or None)
        except (TypeError, ValueError):
            continue
    return out


_DP = {}                 # iid -> {g1, g2, t0, son, sira, mac, lig, mid}: dakika pazarı takibi (10 dk, 60 sn arayla)
DP_SURE, DP_ARA = 600, 60


def _dk_pazar_ad(st):
    try:
        from iddaa_ani import pazar_cfg
        return pazar_cfg(st)
    except Exception:
        return None


def dk_pazar_yaz(c, iid, d, dk, now, ilk=False):
    """06.12 kullanıcı: iddaa canlı pazarlarından dakika bazlı olanları (ad 'dk' / 'aralık' içeren) açık+askıda hepsiyle kaydet.
    İlk kayıtta BÜTÜN pazarlar (ad/yapı öğrenmek için), sonrakilerde sadece dakika pazarları."""
    T = _DP.get(iid)
    if not T:
        return
    M = []
    for m in d.get("m", []):
        st = str(m.get("st"))
        if st == "14":
            continue
        ad = _dk_pazar_ad(st)
        a_ = str(ad or "").lower()
        if not ilk and ad and "dk" not in a_ and "aral" not in a_ and "dakika" not in a_:
            continue
        M.append({"st": st, "ad": ad, "sov": m.get("sov"), "s": m.get("s"),
                  "x": {k: v for k, v in m.items() if k not in ("o", "st", "sov", "s")},
                  "o": {str(x.get("n")).strip(): x.get("odd") for x in m.get("o", [])}})
    try:
        c.execute("INSERT INTO dakpazar (iid, g1, g2, t, dk, sira, mac, lig, mid, m) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (iid, T["g1"], T["g2"], now, dk, T["sira"], T["mac"], T["lig"], T["mid"], json.dumps(M, ensure_ascii=False)))
        T["sira"] += 1; T["son"] = now
    except sqlite3.IntegrityError:
        pass


_coklu = {}
IDLINK = "https://www.iddaa.com/program/futbol/mac-detay/2/{}/tum-oranlar"


def liste_yaz():
    now = time.time()
    for k in [k for k, v in _liste.items() if now - v["t"] > 180]:
        del _liste[k]
    for k in [k for k, v in _coklu.items() if now - v["t"] > 1200]:
        del _coklu[k]
    tmp = LISTE + ".tmp"
    json.dump({"at": int(now), "liste": sorted(_liste.values(), key=lambda v: v["r"]),
               "coklu": sorted(_coklu.values(), key=lambda v: -v["n"])}, open(tmp, "w"), ensure_ascii=False)
    os.replace(tmp, LISTE)


_pos = [None]


def oku_tt():
    if not os.path.exists(TT):
        return []
    with open(TT, "rb") as f:
        f.seek(0, 2); n = f.tell()
        if _pos[0] is None or _pos[0] > n:
            _pos[0] = max(0, n - 3_000_000)
        f.seek(_pos[0]); b = f.read(); _pos[0] = n
    out = []
    for l in b.decode("utf-8", "ignore").splitlines():
        try:
            x = json.loads(l)
        except ValueError:
            continue
        if time.time() - x.get("t", 0) <= 150 and x.get("mid") and x.get("odd"):
            out.append(x)
    return out


_ad = {}


def ad(mid):
    if mid not in _ad:
        a = _get(f"https://data.7mdt.com/goaldata/en/{mid}.js")
        gg = lambda k: (re.search(rf"{k}\s*=\s*'((?:[^'\\]|\\.)*)'", a) or [None, "?"])[1]
        _ad[mid] = f"{gg('d_ta')} - {gg('d_tb')}"
    return _ad[mid]


# ---------------------------------------------------------------- 30.11: doğrudan iddaa canlı tarama (test_tum'a bağlı değil)
_B = [None]
PROG = {"t": 0, "canli": {}}
EVL = {"t": 0, "I": []}
ESL = {}
_ouc = {}


def B():
    if _B[0] is None:
        sys.path.insert(0, "/root/iddaa-bot")
        cwd = os.getcwd()
        import m7_bot
        os.chdir(cwd)
        _B[0] = m7_bot
    return _B[0]


def pin_ou(mid):
    """7M Pinnacle canlı Alt/Üst [(t, cz, üst, alt, g1, g2)] (20 sn önbellek)"""
    t, L = _ouc.get(mid, (0, None))
    if L is not None and time.time() - t < 20:
        return L
    L = []
    for blk in re.split(r"p\['\d+'\]\s*=\s*", _get(PC.OUURL.format(mid, int(time.time() * 1000))))[1:]:
        if "'name':'Pinnacle Sports'" not in blk[:120]:
            continue
        for e in re.findall(r"\{([^{}]*'dt':[^{}]*)\}", blk):
            g = dict(re.findall(r"'(\w+)':'([^']*)'", e)); sk = re.findall(r"\d+", g.get("score", ""))
            try:
                tt = PC.t8(g["dt"])
                if tt and len(sk) >= 2:
                    L.append((tt, float(g["p3"]), float(g["p1"]), float(g["p2"]), int(sk[0]), int(sk[1])))
            except (KeyError, ValueError, TypeError):
                continue
    L.sort()
    _ouc[mid] = (time.time(), L)
    return L


def program():
    if time.time() - PROG["t"] < 60 and PROG["canli"]:
        return
    b = B()
    P = b.m7_program()
    if not P:
        return
    C = {}
    for i, x in P.items():
        if x["durum"] in (1, 2, 3):
            a = b.m7_ad(i)
            if a and a[0]:
                C[i] = {"ta": a[0], "tb": a[1], "lig": a[2], "ko": x["ko"]}
    PROG["t"], PROG["canli"] = time.time(), C


def esles(e):
    b = B()
    if e["i"] in ESL and ESL[e["i"]] in PROG["canli"]:
        return ESL[e["i"]]
    xs = e.get("d")
    xs = float(xs) / (1000 if xs and float(xs) > 1e12 else 1) if xs else None
    ok = lambda c: not xs or not c["ko"] or -1800 <= c["ko"].timestamp() - xs <= 4500
    bul = [i for i, c in PROG["canli"].items() if b.benzer(c["ta"], e.get("hn")) and b.benzer(c["tb"], e.get("an"))]
    if len(bul) > 1:
        bul = [i for i in bul if ok(PROG["canli"][i])]
    if not bul and xs:
        bul = [i for i, c in PROG["canli"].items() if ok(c) and (
            (b.benzer(c["ta"], e.get("hn")) and b._gevsek(c["tb"], e.get("an"))) or (b.benzer(c["tb"], e.get("an")) and b._gevsek(c["ta"], e.get("hn"))))]
    if len(bul) == 1:
        ESL[e["i"]] = bul[0]
        return bul[0]
    return None


def etiket(yon, r, dk, L, to):
    """30.11 hafta sonu verisi (ucuz_deger.py): bant -> ne oynanır. (etiket, sınıf)"""
    ters = f"Alt {L:g}" if yon == "Üst" else f"Üst {L:g}"
    o = f" @{to}" if to else ""
    if yon == "Üst" and dk >= 70:
        return ("OYNAMA (70'+ Üst)", "no")
    if yon == "Üst" and dk <= 30 and r <= 0.30:
        return (f"DÜZ: Üst {L:g}  (dk≤30 r≤0.30: 6/13 +%50)", "duz")
    if yon == "Üst" and 0.30 <= r < 0.35:
        return (f"★ TERS: {ters}{o}  (13/14)", "ters")
    if yon == "Üst" and 0.10 <= r < 0.25:
        return (f"TERS: {ters}{o}  (%70-83)", "ters")
    if yon == "Alt":
        return (f"TERS: {ters}{o}  (15/27)", "ters")
    if yon == "Üst" and r >= 0.40 and dk < 30:
        return (f"DÜZ: Üst {L:g}  (10/14)", "duz")
    return ("", "")


def oyna_sec(yon, L, od, to, sinif):
    """Kartın OYNA butonu hangi bahis için: etikete göre. OYNAMA -> None."""
    if sinif == "no":
        return None
    if sinif == "ters":
        return {"sec": f"MS {'Alt' if yon == 'Üst' else 'Üst'} {L:g}", "oran": to, "not": "TERS"}
    return {"sec": f"MS {yon} {L:g}", "oran": od, "not": "DÜZ" if sinif == "duz" else "sinyal"}


def tur(c):
    """iddaa'daki BÜTÜN canlı futbol maçları: maç sonu Alt/Üst (st 14) her çizgi, Üst ve Alt; Pinnacle (7M) gol beklentisiyle değer; ≤ ESIK -> sinyal"""
    b = B()
    program()
    if time.time() - EVL["t"] >= 30 or not EVL["I"]:
        try:
            EVL["I"] = [x for x in b.s.get(b.EVENTS, timeout=15).json().get("data", {}).get("events", []) if x.get("il")]
            EVL["t"] = time.time()
        except Exception:
            pass
    now = int(time.time())
    n_mac = n_esl = n_pin = yeni = 0
    for e in EVL["I"]:
        n_mac += 1
        mid = esles(e)
        if not mid:
            continue
        n_esl += 1
        try:
            d = SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{e['i']}", timeout=10).json().get("data") or {}
        except Exception:
            continue
        sc = d.get("sc") or {}
        try:
            g1, g2 = int((sc.get("ht") or {}).get("c") or 0), int((sc.get("at") or {}).get("c") or 0)
            dk = float(b.num(sc.get("min")) or 0)
            kirmizi = int((sc.get("ht") or {}).get("rc") or 0) + int((sc.get("at") or {}).get("rc") or 0)
        except Exception:
            continue
        if e["i"] in _coklu and _coklu[e["i"]]["skor"] != f"{g1}-{g2}":
            del _coklu[e["i"]]                                   # skor değişti: 3+ kartı kalkar
        son = c.execute("SELECT g1, g2 FROM skor WHERE iid=? ORDER BY t DESC LIMIT 1", (e["i"],)).fetchone()
        if son != (g1, g2):
            c.execute("INSERT INTO skor VALUES (?,?,?,?)", (e["i"], now, g1, g2))
        T_ = _DP.get(e["i"])
        if T_:                                       # 06.12: dakika pazarı takibi — gol gelince son kayıt, 10 dk dolunca biter
            if (g1, g2) != (T_["g1"], T_["g2"]):
                _guvenli(dk_pazar_yaz, c, e["i"], d, dk, now); _DP.pop(e["i"], None)
            elif now - T_["t0"] > DP_SURE:
                _DP.pop(e["i"], None)
            elif now - T_["son"] >= DP_ARA:
                _guvenli(dk_pazar_yaz, c, e["i"], d, dk, now)
        if dk > DK_MAX:
            continue
        O = [o for o in pin_ou(mid) if (o[4], o[5]) == (g1, g2) and now - o[0] <= 600]
        if not O:
            continue
        o = O[-1]
        try:
            lam = PC._lam(o[1], g1 + g2, o[2], o[3])
        except Exception:
            continue
        n_pin += 1
        CZ = {}
        for m in d.get("m", []):
            if str(m.get("st")) != "14" or m.get("s") != 1:
                continue
            try:
                L = float(m.get("sov"))
            except (TypeError, ValueError):
                continue
            od = {str(x.get("n")).strip(): b.num(x.get("odd")) for x in m.get("o", [])}
            CZ[L] = (od.get("Üst"), od.get("Alt"))
        g = g1 + g2
        try:
            bekle_kontrol(c, e["i"], g1, g2, dk, CZ, now)
        except Exception as ex:
            log("HATA bekle", type(ex).__name__, str(ex)[:120])
        for L, (u_, _a) in CZ.items():                  # 03.12 kullanıcı: iddaa Üst oranı geçmişi (son 2 dk, aynı skor) -> sinyalde düşüş yüzdesi
            if u_:
                h_ = [x for x in _IH.get((e["i"], L), []) if now - x[0] <= 120 and x[2] == g]
                h_.append((now, u_, g)); _IH[(e["i"], L)] = h_
        mac = f"{e.get('hn')} - {e.get('an')}"
        lig = (PROG["canli"].get(mid) or {}).get("lig") or ""
        cizgiler = [{"c": L, "ust": u, "alt": a_} for L, (u, a_) in sorted(CZ.items()) if L > g]
        ust_bu = []
        for L, (u, a_) in CZ.items():
            if L <= g or abs(L * 2 - round(L * 2)) > 1e-9 or round(L * 2) % 2 == 0:
                continue
            try:
                pu = 1 / PC._ust_adil(L, g, lam)
            except Exception:
                continue
            for nn, od in (("Üst", u), ("Alt", a_)):
                p = pu if nn == "Üst" else 1 - pu
                if not od or od <= 1 or not 0.02 <= p <= 0.98:
                    continue
                r = od * p
                if r > ESIK:
                    continue
                sinyal = f"{nn} {L:g}"
                to = a_ if nn == "Üst" else u
                if nn == "Üst":
                    ust_bu.append((L, od, round(r, 2)))
                try:
                    hx = [x[1] for x in _IH.get((e["i"], L), []) if now - x[0] <= 120] if nn == "Üst" else []
                    idus = round(1 - od / max(hx), 4) if len(hx) >= 2 and max(hx) > 0 else None
                    c.execute("INSERT INTO iz (key, t, iid, mac, dk, g1, g2, sinyal, cz, oran, adil, r, cizgiler, mid, kirmizi, ters_oran, lig, idd_dus) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (f"{e['i']}|{sinyal}|{g1}-{g2}", now, e["i"], mac, dk, g1, g2, sinyal, L, od, round(1 / p, 2), round(r, 3),
                               json.dumps({str(k): v[0] for k, v in CZ.items()}), mid, kirmizi, to, lig, idus))
                    yeni += 1
                    log(f"SİNYAL {mac} | {dk:.0f}' {g1}-{g2}{' 🟥' if kirmizi else ''} | {sinyal} iddaa {od} · adil {1 / p:.2f} · değer {r:.2f}")
                except sqlite3.IntegrityError:
                    pass
                _liste[f"{e['i']}|{sinyal}"] = {"t": now, "mac": mac, "dk": int(dk), "skor": f"{g1}-{g2}", "sinyal": sinyal, "oran": od,
                                                "adil": round(1 / p, 2), "r": round(r, 3), "kirmizi": kirmizi, "cizgiler": cizgiler,
                                                "ters_oran": to, "etiket": etiket(nn, r, dk, L, to), "iid": e["i"], "link": IDLINK.format(e["i"]), "lig": lig,
                                                "oyna": oyna_sec(nn, L, od, to, etiket(nn, r, dk, L, to)[1])}
        if len(ust_bu) >= 3:
            ust_bu.sort()
            oc = ust_bu[(len(ust_bu) - 1) // 2]
            p1 = (CZ.get(g + 0.5) or (None, None))[0]
            yeni_mi = e["i"] not in _coklu or _coklu[e["i"]]["skor"] != f"{g1}-{g2}"
            ilk = now if yeni_mi else _coklu[e["i"]].get("ilk", now)
            ilk_dk = int(dk) if yeni_mi else _coklu[e["i"]].get("ilk_dk", int(dk))
            _coklu[e["i"]] = {"t": now, "mac": mac, "dk": int(dk), "skor": f"{g1}-{g2}", "n": len(ust_bu), "kirmizi": kirmizi,
                              "cizgiler": [{"c": L, "o": o_, "r": rr} for L, o_, rr in ust_bu],
                              "orta": oc[0], "orta_oran": oc[1], "p1": g + 0.5, "p1_oran": p1,
                              "p2": g + 1.5, "p2_oran": (CZ.get(g + 1.5) or (None, None))[0],   # 09.12 kullanıcı: OYNA = +2 gol
                              "barem": [{"c": L, "ust": u, "alt": a_} for L, (u, a_) in sorted(CZ.items()) if L > g],
                              "iid": e["i"], "link": IDLINK.format(e["i"]), "mid": mid, "g1": g1, "g2": g2, "lig": lig,
                              "ilk": ilk, "ilk_dk": ilk_dk, "ilk_saat": datetime.fromtimestamp(ilk, TR).strftime("%H:%M"),
                              "dmin": round(min(rr for _, _, rr in ust_bu), 3)}
            try:                                             # 06.12 kullanıcı: grup etiketi (ilk görüldüğü dakikaya göre)
                du3 = c.execute("SELECT MAX(idd_dus) FROM iz WHERE iid=? AND g1=? AND g2=? AND sinyal LIKE 'Üst%'", (e["i"], g1, g2)).fetchone()[0]
                tg = c.execute("SELECT t, g1, g2 FROM skor WHERE iid=? ORDER BY t DESC LIMIT 1", (e["i"],)).fetchone()
                sg_ = (ilk - tg[0]) if tg and (tg[1], tg[2]) == (g1, g2) else None   # 09.12: 3+ ilk görüldüğünde son golden bu yana sn
                _coklu[e["i"]]["songol"] = sg_
                _coklu[e["i"]]["grup"] = grup3(ilk_dk, [rr for _, _, rr in ust_bu], du3, sg_)
            except Exception:
                _coklu[e["i"]]["grup"] = None
            if yeni_mi and e["i"] not in _DP and not c.execute("SELECT 1 FROM dakpazar WHERE iid=? AND g1=? AND g2=?", (e["i"], g1, g2)).fetchone():
                _DP[e["i"]] = {"g1": g1, "g2": g2, "t0": now, "son": 0, "sira": 0, "mac": mac, "lig": lig, "mid": mid}
                _guvenli(dk_pazar_yaz, c, e["i"], d, dk, now, True)
            if yeni_mi:
                log(f"🔥 {len(ust_bu)} SİNYAL {mac} | {dk:.0f}' {g1}-{g2} | orta Üst {oc[0]:g} @{oc[1]} · skor+1 Üst {g + 0.5:g} @{p1}")
            if dk < BEK_DK_SON:
                if not c.execute("SELECT 1 FROM bekle WHERE iid=? AND g1=? AND g2=?", (e["i"], g1, g2)).fetchone():
                    du = c.execute("SELECT MAX(idd_dus) FROM iz WHERE iid=? AND g1=? AND g2=? AND sinyal LIKE 'Üst%'", (e["i"], g1, g2)).fetchone()[0]
                    tr_ = "sert düşüş" if du is not None and du >= BEK_SERT else "normal"
                    c.execute("INSERT INTO bekle (iid, g1, g2, t0, dk0, mac, lig, mid, durum, tur, dus) VALUES (?,?,?,?,?,?,?,?,'takip',?,?)",
                              (e["i"], g1, g2, now, dk, mac, lig, mid, tr_, du))
        time.sleep(0.15)
    c.commit()
    try:
        liste_yaz()
    except Exception as ex:
        log("liste yazılamadı", ex)
    return n_mac, n_esl, n_pin, yeni


def _goaloo(mac, t, dk):
    """04.12: iddaa'da sonuç yoksa Goaloo (yalnız BİTMİŞ maç, iki takım adı eşleşmeli). başlama ≈ sinyal anı − dakika"""
    try:
        from iddaa_ani import goaloo_sonuc
        bas = t - 60 * ((dk or 0) + (15 if (dk or 0) > 45 else 0))
        r = goaloo_sonuc(mac, bas)
        return r if r and r[0] is not None else None
    except Exception:
        return None


# başa baş oran (ucuz_gol_dk.py, 05.12, 63 maç): sinyalden sonra W dk gol olmadıysa (+1 gol, +2 gol)
BEK_BB = ((3, 1.07, 1.50), (8, 1.14, 1.83), (13, 1.17, 1.83), (16, 1.22, 1.83))
BEK_SERT = 0.15            # iddaa Üst oranı son 2 dk'da %15+ düştüyse "sert düşüş" (gol anı / tehlikeli atak), değilse "normal"
BEK_PAY, BEK_SURE, BEK_DK_SON, BEK_TUTAR = 1.10, 15, 80, 50.0


def bekle_kontrol(c, iid, g1, g2, dk, CZ, now):
    for t0, dk0, mac, lig, bg1, bg2, btur in c.execute("SELECT t0, dk0, mac, lig, g1, g2, tur FROM bekle WHERE iid=? AND durum='takip'", (iid,)).fetchall():
        W = dk - dk0
        if (g1, g2) != (bg1, bg2):
            c.execute("UPDATE bekle SET durum='bitti', neden=? WHERE iid=? AND g1=? AND g2=?", (f"gol geldi ({W:.0f}. dk)", iid, bg1, bg2)); continue
        if W > BEK_SURE or dk >= BEK_DK_SON:
            c.execute("UPDATE bekle SET durum='bitti', neden=? WHERE iid=? AND g1=? AND g2=?",
                      ("15 dk doldu" if W > BEK_SURE else "80. dk", iid, bg1, bg2)); continue
        bb = next((x for x in BEK_BB if W < x[0]), BEK_BB[-1])
        g = g1 + g2
        for tip, ek, b in (("+1 gol", 0.5, bb[1]), ("+2 gol", 1.5, bb[2])):
            key = f"{iid}|{g1}-{g2}|{tip}"
            if c.execute("SELECT 1 FROM bkupon WHERE key=?", (key,)).fetchone():
                continue
            o = (CZ.get(g + ek) or (None, None))[0]
            esik = round(b * BEK_PAY, 2)
            if o and o >= esik:
                c.execute("INSERT INTO bkupon (key, iid, t, dk, bekleme, skor, tip, cizgi, oran, esik, tutar, mac, lig, tur) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (key, iid, now, dk, round(W, 1), f"{g1}-{g2}", tip, g + ek, o, esik, BEK_TUTAR, mac, lig, btur or "normal"))
                log(f"⏱ DEĞER BEKLE kupon {mac} | {dk:.0f}' {g1}-{g2} | {tip} Üst {g + ek:g} @{o} (eşik {esik}, {W:.0f} dk beklendi)")


def _guvenli(f, *a):
    try:
        return f(*a)
    except Exception as ex:
        log("HATA", f.__name__, type(ex).__name__, str(ex)[:120]); return None


def bekle_ozet(c):
    R = c.execute("SELECT key, t, dk, bekleme, skor, tip, cizgi, oran, esik, tutar, mac, lig, h, a, kaz, COALESCE(tur, 'normal') FROM bkupon ORDER BY t DESC").fetchall()
    B = [r for r in R if r[14] is not None]
    def g(X):
        n = len(X); w = sum(r[14] for r in X); net = sum(r[9] * (r[7] - 1) if r[14] else -r[9] for r in X)
        return {"n": n, "tut": w, "net": round(net), "roi": round(100 * net / sum(r[9] for r in X)) if n else None,
                "ima": round(100 * sum(1 / r[7] for r in X) / n) if n else None}
    gr = [{"ad": "TOPLAM", **g(B)}]
    gr += [{"ad": t, **g([r for r in B if r[5] == t])} for t in ("+1 gol", "+2 gol") if any(r[5] == t for r in B)]
    gr += [{"ad": f"{tr_} · {t}", **g([r for r in B if r[15] == tr_ and r[5] == t])} for tr_ in ("normal", "sert düşüş") for t in ("+1 gol", "+2 gol")
           if any(r[15] == tr_ and r[5] == t for r in B)]
    gr += [{"ad": ad, **g([r for r in B if a_ <= r[3] < b_])} for a_, b_, ad in ((0, 3, "hemen (0–2 dk)"), (3, 8, "3–7 dk bekleyip"), (8, 16, "8–15 dk bekleyip"))
           if any(a_ <= r[3] < b_ for r in B)]
    T = c.execute("SELECT COUNT(*), SUM(durum='takip') FROM bekle").fetchone()
    return {"grup": gr, "acik": sum(1 for r in R if r[14] is None), "takip": T[1] or 0, "toplam_takip": T[0] or 0,
            "L": [{"t": datetime.fromtimestamp(r[1], TR).strftime("%d.%m %H:%M"), "dk": int(r[2]), "bekleme": r[3], "skor": r[4], "tip": r[5],
                   "cizgi": r[6], "oran": r[7], "esik": r[8], "mac": r[10], "lig": r[11] or "", "son": None if r[12] is None else f"{r[12]}-{r[13]}",
                   "kaz": r[14], "tur": r[15], "net": None if r[14] is None else round(r[9] * (r[7] - 1) if r[14] else -r[9])} for r in R[:80]]}


def sonuclandir(c):
    import iddaa_skor
    for key, iid, bahis, cz, mac, t, dk in c.execute("SELECT key, iid, bahis, cizgi, mac, t, dk FROM kupon WHERE kaz IS NULL AND t < ?",
                                                     (int(time.time()) - 1800,)).fetchall():
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        if not r or r[0] is None:
            r = _goaloo(mac, t, dk)
        if not r or r[0] is None:
            continue
        h, a = r[0], r[1]
        w = (h > a) if bahis == "MS 1" else (a > h) if bahis == "MS 2" else (h + a > cz)
        c.execute("UPDATE kupon SET h=?, a=?, kaz=? WHERE key=?", (h, a, int(w), key))
    for key, iid, cz, mac, t, dk in c.execute("SELECT key, iid, cizgi, mac, t, dk FROM bkupon WHERE kaz IS NULL AND t < ?",
                                              (int(time.time()) - 1800,)).fetchall():
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        if not r or r[0] is None:
            r = _goaloo(mac, t, dk)
        if not r or r[0] is None:
            continue
        c.execute("UPDATE bkupon SET h=?, a=?, kaz=? WHERE key=?", (r[0], r[1], int(r[0] + r[1] > cz), key))
    c.commit()


OZET = os.path.join(KOK, "data", "ucuz_ozet.json")
_IH = {}            # (iid, çizgi) -> [(t, iddaa Üst oranı, toplam gol)] son 2 dk


def tt_tara(iidler):
    """test_tum: iid -> mid, iid -> [(t, toplam gol)] (skor değişimleri)"""
    MID, SK = {}, {}
    if not iidler or not os.path.exists(TT):
        return MID, SK
    for l in open(TT, errors="ignore"):
        if '"iid"' not in l:
            continue
        try:
            x = json.loads(l)
        except ValueError:
            continue
        i = x.get("iid")
        if i not in iidler:
            continue
        if x.get("mid"):
            MID[i] = int(x["mid"])
        try:
            g = int(x["g1"]) + int(x["g2"])
        except (KeyError, ValueError, TypeError):
            continue
        L = SK.setdefault(i, [])
        if not L or L[-1][1] != g:
            L.append((x["t"], g))
    return MID, SK


def ozet(c):
    """iz tablosundaki sinyalleri sonuçlandır; değişkenler: sinyal çizgisinin kendisi, Üst L-1, L-2, L-3 (iddaa'nın o anki oranı ≥ 1.25)"""
    import iddaa_skor
    import canli_madenci as CM
    try:
        c.execute("ALTER TABLE iz ADD COLUMN gol_sn INTEGER")
    except sqlite3.OperationalError:
        pass
    bek = c.execute("SELECT key, iid, t, mid, mac, dk FROM iz WHERE h IS NULL AND t < ?", (int(time.time()) - 1800,)).fetchall()
    gsz = c.execute("SELECT key, iid, t, g1, g2 FROM iz WHERE gol_sn IS NULL").fetchall()
    MID, SK = tt_tara({r[1] for r in bek if not r[3]} | {r[1] for r in gsz})
    for key, iid, t, mid_, mac_, dk_ in bek:
        if mid_:
            MID[iid] = mid_
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        if not r or r[0] is None:
            r = _goaloo(mac_, t, dk_)
        if (not r or r[0] is None) and MID.get(iid) and time.time() - t > 3 * 3600:
            try:
                r = CM._m7_sonuc(MID[iid])                     # 29.11: iddaa sonucu yoksa 7M
            except Exception:
                r = None
        if r and r[0] is not None:
            c.execute("UPDATE iz SET h=?, a=? WHERE key=?", (r[0], r[1], key))
    for key, iid, t, g1, g2 in gsz:                           # 29.11: sinyalden sonra iddaa'da skor kaç sn sonra değişti (gol)
        L = [(tt, a1 + a2) for tt, a1, a2 in c.execute("SELECT t, g1, g2 FROM skor WHERE iid=? ORDER BY t", (iid,))] or SK.get(iid)
        if not L:
            continue
        gs = next((tt for tt, g in L if tt > t and g != g1 + g2), None)
        if gs is not None:
            c.execute("UPDATE iz SET gol_sn=? WHERE key=?", (int(gs - t), key))
        elif time.time() - t > 3 * 3600:
            c.execute("UPDATE iz SET gol_sn=-1 WHERE key=?", (key,))   # gol gelmedi
    c.commit()
    for iid_, mid_ in c.execute("SELECT DISTINCT iid, mid FROM iz WHERE lig IS NULL AND mid IS NOT NULL LIMIT 40").fetchall():
        try:
            a_ = B().m7_ad(mid_)
        except Exception:
            a_ = None
        c.execute("UPDATE iz SET lig=? WHERE iid=? AND lig IS NULL", ((a_[2] if a_ and len(a_) > 2 else "") or "", iid_))
    c.commit()
    LIG = {i: l for i, l in c.execute("SELECT iid, MAX(lig) FROM iz GROUP BY iid")}
    VAR = ("sinyal çizgisi", "Üst L-1", "Üst L-2", "Üst L-3", "skor +1 gol")
    BAND = ("0-30'", "30-60'", "60-70'", "70'+")
    T = {(v, b): [0, 0, 0.0] for v in VAR for b in BAND + ("TOPLAM",)}
    SON = []
    n_s = n_b = 0
    # 29.11: maç+skor başına TEK sinyal — o skorda ucuz görülen en uzak (en yüksek) Üst çizgisi
    TEK = {}
    for row in c.execute("SELECT mac, sinyal, cz, g1, g2, dk, cizgiler, h, a, t, iid FROM iz WHERE sinyal LIKE 'Üst%' ORDER BY t"):
        k = (row[10], row[3], row[4])
        if k not in TEK or row[2] > TEK[k][2]:
            TEK[k] = row
    GS = {k: v for k, v in c.execute("SELECT key, gol_sn FROM iz")}
    for mac, sinyal, cz, g1, g2, dk, cj, h, a, t, _iid in sorted(TEK.values(), key=lambda r: r[9]):
        n_s += 1
        if h is None:
            continue
        n_b += 1
        Cz = {float(k): v for k, v in json.loads(cj or "{}").items() if v}
        bd = "0-30'" if dk < 30 else "30-60'" if dk < 60 else "60-70'" if dk < 70 else "70'+"
        sat = {"t": datetime.fromtimestamp(t, TR).strftime("%d.%m %H:%M"), "mac": mac, "lig": LIG.get(_iid) or "", "dk": int(dk), "skor": f"{g1}-{g2}", "sinyal": sinyal,
               "son": f"{h}-{a}", "v": []}
        for ad_, L in zip(VAR, (cz, cz - 1, cz - 2, cz - 3, g1 + g2 + 0.5)):
            o = Cz.get(L)
            if L <= g1 + g2 or not o or o < MIN_ORAN:
                sat["v"].append(None); continue
            w = h + a > L
            for k in ((ad_, bd), (ad_, "TOPLAM")):
                z = T[k]; z[0] += 1; z[1] += w; z[2] += (o - 1) if w else -1
            sat["v"].append({"c": f"Ü{L:g}", "o": o, "w": bool(w)})
        SON.append(sat)
    hc = lambda z: {"n": z[0], "tut": z[1], "roi": round(100 * z[2] / z[0]) if z[0] else None}
    TUM = tum(c)
    KAY = [dict(zip(("zaman", "iid", "mid", "mac", "dk", "g1", "g2", "kirmizi", "sinyal", "cizgi", "iddaa_oran", "pinnacle_adil", "deger", "iddaa_ust_cizgileri", "son_ev", "son_dep", "gol_sn"), r))
           for r in c.execute("SELECT datetime(t,'unixepoch','+3 hours'), iid, mid, mac, dk, g1, g2, kirmizi, sinyal, cz, oran, adil, r, cizgiler, h, a, gol_sn FROM iz ORDER BY t")]
    out = {"kayit": KAY, "at": int(time.time()), "sinyal": n_s, "biten": n_b, "var": list(VAR), "band": list(BAND) + ["TOPLAM"], "tum": TUM,
           "tum_n": sum(len(g["s"]) for g in TUM),
           "ates": ates_ozet(TUM),
           "kz": kz_tablo(c),
           "bekle": _guvenli(bekle_ozet, c),
           "tablo": [[hc(T[(v, b)]) for b in BAND + ("TOPLAM",)] for v in VAR], "son": SON[-40:][::-1]}
    json.dump(out, open(OZET + ".tmp", "w"), ensure_ascii=False); os.replace(OZET + ".tmp", OZET)
    return out


KZ_BAHIS = (("+1 gol", 0.5), ("+2 gol", 1.5), ("+3 gol", 2.5), ("+4 gol", 3.5))
KZ_DEGER = ((0, 0.20, "değer <0.20"), (0.20, 0.30, "0.20–0.30"), (0.30, 0.40, "0.30–0.40"), (0.40, 9, "0.40+"))
KZ_DUS = ((-9, 0.05, "düşüş <%5"), (0.05, 0.10, "%5–10"), (0.10, 0.20, "%10–20"), (0.20, 9, "%20+"))


def kz_tablo(c):
    """03.12 kullanıcı: TÜM Üst sinyalleri — maç+skor başına ilk sinyal anından sonra +1/+2/+3/+4 gol bahsi (o anki iddaa Üst oranıyla)
    kâr/zarar; değer bandına (iddaa / Pinnacle adil) ve iddaa oranının son 2 dk'daki düşüşüne göre ayrı."""
    ILK = {}
    for t, iid, g1, g2, dk, r, cj, h, a, idus in c.execute(
            "SELECT t, iid, g1, g2, dk, r, cizgiler, h, a, idd_dus FROM iz WHERE sinyal LIKE 'Üst%' AND h IS NOT NULL ORDER BY t"):
        k = (iid, g1, g2)
        if k not in ILK:
            ILK[k] = [t, g1 + g2, r, cj, h + a, idus]
        else:                                           # aynı ilk dakika içindeki sinyallerin en ucuz değeri ve en büyük düşüşü
            z = ILK[k]
            if t - z[0] <= 60:
                z[2] = min(z[2], r) if r is not None else z[2]
                if idus is not None:
                    z[5] = idus if z[5] is None else max(z[5], idus)
    S = []
    for (iid, g1, g2), (t, g, r, cj, top, idus) in ILK.items():
        try:
            Cz = {float(k_): v for k_, v in json.loads(cj or "{}").items() if v}
        except Exception:
            Cz = {}
        S.append((g, r, idus, top - g, Cz))
    dag = [sum(1 for x in S if x[3] == i) for i in range(4)] + [sum(1 for x in S if x[3] >= 4)]
    kol = [("TOPLAM", lambda x: True)] + [(ad, (lambda a_, b_: lambda x: x[1] is not None and a_ <= x[1] < b_)(a, b)) for a, b, ad in KZ_DEGER] \
          + [(ad, (lambda a_, b_: lambda x: x[2] is not None and a_ <= x[2] < b_)(a, b)) for a, b, ad in KZ_DUS] + [("düşüş ?", lambda x: x[2] is None)]
    satir = []
    for bad, ek in KZ_BAHIS:
        hucre = []
        for _, f in kol:
            n = w = 0; net = 0.0; so = 0.0
            for x in S:
                if not f(x):
                    continue
                o = x[4].get(x[0] + ek)
                if not o or o <= 1:
                    continue
                kaz = x[3] > ek
                n += 1; w += kaz; net += (o - 1) if kaz else -1; so += o
            hucre.append({"n": n, "tut": w, "roi": round(100 * net / n) if n else None, "o": round(so / n, 2) if n else None,
                          "gerek": round(n / w, 2) if w else None})
        satir.append({"ad": bad, "h": hucre})
    return {"n": len(S), "dag": dag, "kol": [k for k, _ in kol], "satir": satir}


def grup3(dk, rs, dus, songol=None):
    """06.12 kullanıcı: 3+ Üst sinyal grubu -> (etiket, css, not)
    09.12 (30 gün, 116 sinyal): golsüz biten 7 sinyalin 7'si de golden ≤1 dk sonra geldi. RİSKLİ = gol yeni (<2 dk) + en düşük değer
    0.15–0.20 (n=21: golsüz %29, +1 %71, +2 %38). Geri kalan 86: golsüz 1, +1 %99, +2 ~%79. Son gol bilinmiyorsa eski kural (<50' + 0.15–0.20)."""
    dmin = min(rs) if rs else 1
    if dk >= 75:
        return ("⚪ GEÇ · dikkate alma", "gec", "75. dk sonrası sinyaller anlamsız (oranlar çok yüksek)")
    if dus is not None and dus >= 0.05:
        return ("🟢 GOLLÜ · düşüş var", "gol", "iddaa son 2 dk'da düşürdü · +1 ~%100 · +2 ~%75 · gol çabuk")
    if 0.15 <= dmin < 0.20 and (songol < 120 if songol is not None else dk < 50):
        return ("🔴 RİSKLİ · oynama", "risk", "gol yeni atıldı + değer 0.15–0.20: golsüz ~%29 · +1 ~%71 · +2 ~%38 (iddaa golden sonra oranı güncelliyor)")
    if dk >= 50:
        return ("⚡ HIZLI GOL", "hiz", "+1 ~%100 · gol çoğunlukla 1–3 dk içinde")
    if dmin >= 0.25:
        return ("⚡ HIZLI GOL", "hiz", "en düşük değer ≥0.25 · +1 ~%100 · gol çoğunlukla 1–5 dk içinde")
    return ("🟢 GOLLÜ", "gol", "+1 ~%100 · +2 ~%75 · ilk gol ~10–15 dk içinde")


def ates_ozet(TUM):
    """01.12 kullanıcı: aynı anda 3+ Üst sinyali gelen bütün maçlar (geçmiş dahil) ayrı listede — orta çizgi sonucu ve iddaa oranıyla ROI"""
    L = sorted((g for g in TUM if g.get("ates")), key=lambda g: -g["s"][0]["ts"])
    B = [g for g in L if g["ates"]["tut"] is not None]
    w = sum(1 for g in B if g["ates"]["tut"])
    net = sum((g["ates"]["oran"] - 1) if g["ates"]["tut"] else -1 for g in B)
    GR = {}
    for g in B:
        if not g["son"] or not g["ates"].get("grup"):
            continue
        try:
            ek = sum(map(int, g["son"].split("-"))) - sum(map(int, g["skor"].split("-")))
        except ValueError:
            continue
        z = GR.setdefault(g["ates"]["grup"][0], {"ad": g["ates"]["grup"][0], "css": g["ates"]["grup"][1], "n": 0, "g0": 0, "g1": 0, "g2": 0, "g3": 0})
        z["n"] += 1; z["g0"] += ek <= 0; z["g1"] += ek >= 1; z["g2"] += ek >= 2; z["g3"] += ek >= 3
    sira = {"risk": 0, "gol": 1, "hiz": 2, "gec": 3}
    # 09.12 kullanıcı: kartta +1 / +2 / +3 ihtimali ve golün kaç dk içinde geleceği — oynanabilir gruplar (riskli/geç hariç), grup bazında + genel
    ZM = {}
    for g in B:
        css = (g["ates"].get("grup") or ("", ""))[1]
        if css in ("risk", "gec") or not g["son"]:
            continue
        try:
            ek = sum(map(int, g["son"].split("-"))) - sum(map(int, g["skor"].split("-")))
        except ValueError:
            continue
        for k in (css, "hepsi"):
            z = ZM.setdefault(k, {"n": 0, "k": [0, 0, 0], "t": [[], [], []]})
            z["n"] += 1
            gz = g["ates"].get("gz") or []
            for j in range(3):
                if ek >= j + 1:
                    z["k"][j] += 1
                    if len(gz) > j:
                        z["t"][j].append(gz[j])
    zaman = {}
    for k, z in ZM.items():
        if z["n"] < 8:
            continue
        zaman[k] = {"n": z["n"], "p": [round(100 * x / z["n"]) for x in z["k"]],
                    "dk": [round(sorted(T)[len(T) // 2] / 60) if len(T) >= 3 else None for T in z["t"]]}
    B2 = [g for g in L if g["ates"].get("tut2") is not None and (g["ates"].get("grup") or ("", ""))[1] != "gec"]
    B2o = [g for g in B2 if g["ates"].get("p2_oran")]
    p2 = {"biten": len(B2), "tutan": sum(1 for g in B2 if g["ates"]["tut2"]), "n_oran": len(B2o),
          "roi": round(100 * sum((g["ates"]["p2_oran"] - 1) if g["ates"]["tut2"] else -1 for g in B2o) / len(B2o)) if B2o else None}
    return {"n": len(L), "biten": len(B), "tutan": w, "roi": round(100 * net / len(B)) if B else None, "p2": p2, "zaman": zaman,
            "gruplar": sorted(GR.values(), key=lambda z: (sira.get(z["css"], 9), z["ad"])),
            "L": [{"mac": g["mac"], "lig": g.get("lig"), "skor": g["skor"], "son": g["son"], "link": g.get("link"),
                   "tarih": g["s"][0]["t"][:5], **g["ates"]} for g in L]}


def _songol(c, iid, t, g1, g2):
    """t anında skor (g1, g2) kaç sn'dir böyle (skor tablosu sadece değişimleri tutar); bilinmiyorsa None"""
    r = c.execute("SELECT t, g1, g2 FROM skor WHERE iid=? AND t<=? ORDER BY t DESC LIMIT 1", (iid, t)).fetchone()
    return (t - r[0]) if r and (r[1], r[2]) == (g1, g2) else None


def _gol_zamanlari(c, iid, t, g):
    """sinyalden sonra 1., 2., 3. gerçek golün sn cinsinden zamanı (2 dk içinde geri alınan gol sayılmaz)"""
    L = c.execute("SELECT t, g1, g2 FROM skor WHERE iid=? AND t>? ORDER BY t", (iid, t)).fetchall()
    out, en = [], g
    for i, (tt, a1, a2) in enumerate(L):
        top = a1 + a2
        if top <= en:
            continue
        if any(x[1] + x[2] < top for x in L[i + 1:] if x[0] - tt <= 120):
            continue
        out += [tt - t] * (top - en)
        en = top
        if len(out) >= 3:
            break
    return out[:3]


def tum(c):
    """Bütün sinyaller: maç+skor grupları; her grupta kaçıncı dakikada hangi çizgiler ucuz göründü, aynı anda kaç sinyal, sonuç"""
    G = {}
    LIG = {i: l for i, l in c.execute("SELECT iid, MAX(lig) FROM iz GROUP BY iid")}
    for t, iid, mac, dk, g1, g2, sinyal, cz, oran, adil, r, h, a, gsn, idus, czj in c.execute(
            "SELECT t, iid, mac, dk, g1, g2, sinyal, cz, oran, adil, r, h, a, gol_sn, idd_dus, cizgiler FROM iz ORDER BY t"):
        G.setdefault((iid, g1, g2), {"mac": mac, "lig": LIG.get(iid) or "", "iid": iid, "link": IDLINK.format(iid), "skor": f"{g1}-{g2}", "son": f"{h}-{a}" if h is not None else None, "s": []})["s"].append(
            {"t": datetime.fromtimestamp(t, TR).strftime("%d.%m %H:%M:%S"), "ts": t, "dk": int(dk), "sinyal": sinyal, "cz": cz, "oran": oran, "adil": adil, "r": r, "dus": idus,
             "gol": (None if gsn is None else "gol yok" if gsn < 0 else f"gol +{gsn} sn"), "czj": czj,
             "tut": (h + a > cz) if h is not None and cz is not None and sinyal.startswith("Üst") else
                    (h + a < cz) if h is not None and cz is not None and sinyal.startswith("Alt") else None})
    out = []
    for k, g in G.items():
        anlar = {}
        for x in g["s"]:
            anlar.setdefault(x["ts"] // 60, []).append(x)
        g["ayni_an_max"] = max(len(v) for v in anlar.values())
        en = max(anlar.values(), key=len)
        us = sorted((x for x in en if x["sinyal"].startswith("Üst")), key=lambda x: x["cz"])
        if len(us) >= 3:
            oc = us[(len(us) - 1) // 2]
            gg = sum(map(int, g["skor"].split("-")))
            try:
                p2o = json.loads(oc.get("czj") or "{}").get(str(gg + 1.5))       # 09.12: +2 gol (skor+1.5 Üst) sinyal anındaki iddaa oranı
            except (ValueError, TypeError):
                p2o = None
            son_t = sum(map(int, g["son"].split("-"))) if g["son"] else None
            g["ates"] = {"orta": oc["cz"], "oran": oc["oran"], "dk": oc["dk"], "saat": oc["t"][6:11], "n": len(us),
                         "p2": gg + 1.5, "p2_oran": p2o, "tut2": None if son_t is None else son_t - gg >= 2,
                         "tut": oc["tut"], "dmin": round(min(x["r"] for x in us), 3),
                         "grup": grup3(us[0]["dk"], [x["r"] for x in us], max((x["dus"] or 0) for x in us), _songol(c, k[0], us[0]["ts"], k[1], k[2]))}
        g["ilk_dk"] = g["s"][0]["dk"]; g["t"] = g["s"][0]["t"]
        if g.get("ates"):                                     # 09.12 kullanıcı: 1. / 2. / 3. gol sinyalden kaç sn sonra (iptal goller hariç)
            g["ates"]["gz"] = _gol_zamanlari(c, k[0], us[0]["ts"], k[1] + k[2])
        if g.get("ates") and not g["son"]:                    # 09.12: sürüyor -> canlı skor (çizgi geçildiyse kartta "tuttu (canlı)")
            r_ = c.execute("SELECT g1, g2 FROM skor WHERE iid=? ORDER BY t DESC LIMIT 1", (g["iid"],)).fetchone()
            if r_:
                g["ates"]["simdi"] = f"{r_[0]}-{r_[1]}"
                g["ates"]["canli2"] = r_[0] + r_[1] > g["ates"]["p2"]
        for x in g["s"]:
            x.pop("czj", None)
        out.append(g)
    out.sort(key=lambda g: (g["son"] is not None, -g["s"][0]["ts"]))     # 30.11: bekleyenler üstte, sonuçlananlar altta
    return out


def calis():
    c = db()
    log(f"DEĞERSİZ ALT/ÜST başladı · iddaa canlı (tüm maçlar) × Pinnacle (7M) · değer ≤ {ESIK} · tur {TUR_SN} sn · kupon yok")
    n, son_s = 0, 0
    while True:
        t0 = time.time()
        try:
            a, e, p, k = tur(c); n += 1
            if n % 10 == 1:
                log(f"iddaa canlı {a} · 7M eşleşen {e} · Pinnacle'lı {p} · yeni sinyal {k} · tur {time.time() - t0:.0f} sn")
            if time.time() - son_s > 600:
                ozet(c); son_s = time.time()
        except Exception as ex:
            log("HATA", type(ex).__name__, str(ex)[:200]); traceback.print_exc(); time.sleep(10)
        time.sleep(max(3, TUR_SN - (time.time() - t0)))


def rapor():
    c = db()
    o = ozet(c)
    print(f"DEĞERSİZ ÜST SİNYALLERİ: {o['sinyal']} · sonuçlanan {o['biten']}  (tutan/oynanabilir · ROI, iddaa'nın o anki oranı, min 1.25)")
    print("  " + " " * 15 + "".join(f"{b:>16s}" for b in o["band"]))
    for v, sat in zip(o["var"], o["tablo"]):
        print("  " + f"{v:15s}" + "".join(f"{(str(z['tut']) + '/' + str(z['n']) + ' ' + (f'{z[chr(114)+chr(111)+chr(105)]:+d}%' if z['roi'] is not None else '')) if z['n'] else '-':>16s}" for z in sat))
    print("-- son sonuçlanan sinyaller")
    for x in o["son"][:20]:
        print(f"  {x['t']} {x['mac'][:28]:28s} {x['dk']}' {x['skor']} sinyal {x['sinyal']} -> son {x['son']} | " + " ".join(f"{z['c']}@{z['o']}{'✓' if z['w'] else '✗'}" for z in x["v"] if z))
    return                                   # 28.11: sanal kupon kapalı, sadece liste + rapor
    K = c.execute("SELECT t, mac, dk, g1, g2, sinyal, sinyal_oran, pin_adil, r, tur, bahis, oran, tutar, h, a, kaz, o_adil, o_r FROM kupon ORDER BY t").fetchall()
    for tur_ in ("Ü-2 + MS", "Ü-3"):
        L = [k for k in K if (k[9] == "Ü-3") == (tur_ == "Ü-3")]
        B = [k for k in L if k[15] is not None]
        net = sum(k[12] * (k[11] - 1) if k[15] else -k[12] for k in B)
        ac = sum(k[12] for k in L if k[15] is None)
        print(f"{'ANA KASA (Ü-2 + MS)' if tur_ != 'Ü-3' else 'KARŞILAŞTIRMA (Ü-3)'}: kasa {KASA0 + net - ac:.0f} TL (başlangıç {KASA0:.0f}) · kupon {len(L)} · biten {len(B)} · tutan {sum(k[15] for k in B)} · "
              f"net {net:+.0f} TL" + (f" · ROI {100 * net / sum(k[12] for k in B):+.1f}%" if B else "") + f" · açık {ac:.0f} TL")
    print("-- kuponlar (son 30)")
    for k in K[-30:]:
        so = f"{k[13]}-{k[14]} {'✓' if k[15] else '✗'}" if k[15] is not None else "bekliyor"
        print(f"  {datetime.fromtimestamp(k[0], TR):%d.%m %H:%M} [{k[9]}] {k[1][:30]:30s} {k[2]:.0f}' {k[3]}-{k[4]} sinyal {k[5]} {k[6]} (adil {k[7]}, r {k[8]}) -> {k[10]} @ {k[11]} (adil {k[16]}, değer {k[17]}) | {so}")
    G = c.execute("SELECT COUNT(*), SUM(neden LIKE '%oranı yok%') FROM gozlem").fetchone()
    print(f"-- gözlem (oynanmayan sinyal): {G[0]} · oynanacak oran kapalı/yok {G[1] or 0}")


def eslesme():
    """iddaa canlı futbol <-> 7M eşleşme teşhisi"""
    b = B(); program()
    I = [x for x in b.s.get(b.EVENTS, timeout=15).json().get("data", {}).get("events", []) if x.get("il")]
    E = [(e, esles(e)) for e in I]
    es = {m for _, m in E if m}
    print(f"iddaa 'il' listesi {len(I)} (başlamamışlar dahil) · 7M canlı {len(PROG['canli'])} · eşleşen {len(es)}")
    print("\n7M'de CANLI ama iddaa'da bulunamayanlar:")
    for i, c in PROG["canli"].items():
        if i in es:
            continue
        ad_ = [e for e in I if b._gevsek(c["ta"], e.get("hn")) or b._gevsek(c["tb"], e.get("an"))]
        print(f"  ✗ {c['ta']} - {c['tb']} [{c['lig']}]  ->  " + ("; ".join(f"{e.get('hn')} - {e.get('an')}" for e in ad_[:3]) or "iddaa'da aday yok"))
    return
    for e, m in E[:400]:
        if m:
            continue
        xs = e.get("d"); xs = float(xs) / (1000 if xs and float(xs) > 1e12 else 1) if xs else None
        ad_ = [(i, c) for i, c in PROG["canli"].items() if b._gevsek(c["ta"], e.get("hn")) or b._gevsek(c["tb"], e.get("an"))]
        ad_ = "; ".join(f"{c['ta']} - {c['tb']} (ko fark {int((c['ko'].timestamp() - xs) / 60) if c['ko'] and xs else '?'} dk)" for i, c in ad_[:3])
        print(f"  ✗ {e.get('hn')} - {e.get('an')}  ->  {ad_ or 'aday yok'}")


def analiz():
    """Biriken değersiz Alt/Üst sinyallerinin taraması. Maç+skor+yön başına TEK sinyal (o skorda ucuz görülen en uzak çizgi).
    Bahisler (sinyal anındaki iddaa oranı ≥ 1.25, 1 birim): Üst sinyalinde sinyal çizgisi / L-1 / L-2 / L-3 / skor+1 gol; Alt sinyalinde sinyal çizgisi.
    Kırılımlar: dakika, değer bandı, gereken gol, skor durumu, bahis oranı bandı — tek tek ve ikili."""
    import itertools
    from collections import defaultdict
    c = db()
    try:
        ozet(c)
    except Exception as ex:
        print("sonuçlandırma hatası:", ex)
    TEK = {}
    for row in c.execute("SELECT t, iid, mac, dk, g1, g2, sinyal, cz, oran, r, cizgiler, h, a FROM iz WHERE h IS NOT NULL ORDER BY t"):
        t, iid, mac, dk, g1, g2, sinyal, cz, oran, r, cj, h, a = row
        yon = sinyal.split()[0]
        k = (iid, g1, g2, yon)
        if k not in TEK or (cz > TEK[k][7] if yon == "Üst" else cz < TEK[k][7]):
            TEK[k] = row
    B = []
    for t, iid, mac, dk, g1, g2, sinyal, cz, oran, r, cj, h, a in TEK.values():
        yon = sinyal.split()[0]; g = g1 + g2; top = h + a
        Cz = {float(k): v for k, v in json.loads(cj or "{}").items() if v}
        f0 = {"dk": "0-30'" if dk < 30 else "30-60'" if dk < 60 else "60-70'" if dk < 70 else "70'+",
              "değer": "d<0.20" if r < 0.2 else "d0.20-0.30" if r < 0.3 else "d0.30-0.40" if r < 0.4 else "d0.40-0.50",
              "sinyal gol": f"sinyal +{min(round(cz + 0.5 - g), 4)}{'+' if round(cz + 0.5 - g) >= 4 else ''} gol",
              "skor": "0-0" if g == 0 else "berabere" if g1 == g2 else "1 fark" if abs(g1 - g2) == 1 else "2+ fark"}
        if yon == "Alt":
            if oran >= MIN_ORAN:
                B.append(dict(f0, bahis="Alt sinyal çizgisi", o=oran, w=top < cz, t=t))
            continue
        for ad_, L in (("Üst sinyal çizgisi", cz), ("Üst L-1", cz - 1), ("Üst L-2", cz - 2), ("Üst L-3", cz - 3), ("skor +1 gol", g + 0.5)):
            o = oran if L == cz else Cz.get(L)
            if L <= g or not o or o < MIN_ORAN:
                continue
            B.append(dict(f0, bahis=ad_, o=o, w=top > L, t=t,
                          oran="o<1.5" if o < 1.5 else "o1.5-2" if o < 2 else "o2-3" if o < 3 else "o3-5" if o < 5 else "o5+"))
    if not B:
        return print("sonuçlanmış sinyal yok")
    T = sorted(e["t"] for e in B); kes = T[len(T) // 2]
    print(f"SONUÇLANMIŞ SİNYAL (maç+skor+yön başına tek): {len(TEK)} · bahis satırı {len(B)} · ilk yarı / ikinci yarı (zaman) ayrımı: {datetime.fromtimestamp(kes, TR):%d.%m %H:%M}")
    st = lambda L: (len(L), sum(e["w"] for e in L), sum((e["o"] - 1) if e["w"] else -1 for e in L))
    fm = lambda z: f"{z[1]:3d}/{z[0]:<3d} ROI {100 * z[2] / z[0]:+6.1f}%" if z[0] else "   -"
    print("\n== BAHİS TÜRÜ (hepsi)")
    for bh in sorted({e["bahis"] for e in B}):
        L = [e for e in B if e["bahis"] == bh]
        print(f"  {bh:20s} {fm(st(L))}   (ort oran {sum(e['o'] for e in L) / len(L):.2f})")
    print("\n== BAHİS × TEK ÖZELLİK (en az 5)")
    for bh in sorted({e["bahis"] for e in B}):
        for ozk in ("dk", "değer", "sinyal gol", "skor", "oran"):
            for v in sorted({e.get(ozk) for e in B if e["bahis"] == bh and e.get(ozk)}):
                L = [e for e in B if e["bahis"] == bh and e.get(ozk) == v]
                if len(L) >= 5:
                    z = st(L)
                    print(f"  {bh:20s} {v:16s} {fm(z)}" + ("  ◀" if z[2] > 0 else ""))
    print("\n== KAZANDIRAN İKİLİLER (bahis × 2 özellik, en az 6, iki zaman yarısında da +)")
    R = []
    for bh in sorted({e["bahis"] for e in B}):
        E = [e for e in B if e["bahis"] == bh]
        for k1, k2 in itertools.combinations(("dk", "değer", "sinyal gol", "skor", "oran"), 2):
            G = defaultdict(list)
            for e in E:
                if e.get(k1) and e.get(k2):
                    G[(e[k1], e[k2])].append(e)
            for key, L in G.items():
                if len(L) < 6:
                    continue
                a_ = [e for e in L if e["t"] < kes]; b_ = [e for e in L if e["t"] >= kes]
                za, zb, z = st(a_), st(b_), st(L)
                if z[2] > 0 and za[0] and zb[0] and za[2] > 0 and zb[2] > 0:
                    R.append((z[2] / z[0], bh, key, z, za, zb))
    R.sort(key=lambda x: -x[0])
    for roi, bh, key, z, za, zb in R[:30]:
        print(f"  {bh:20s} {key[0]:14s} {key[1]:16s} {fm(z)} | 1.yarı {fm(za)} | 2.yarı {fm(zb)}")
    if not R:
        print("  (yok)")


def tum_yaz():
    c = db()
    G = tum(c)
    print(f"BÜTÜN SİNYALLER: {sum(len(g['s']) for g in G)} sinyal · {len(G)} maç/skor grubu (en yeni üstte)")
    for g in G:
        print(f"\n{g['t']} {g['mac']} · skor {g['skor']} · {len(g['s'])} sinyal · aynı anda en çok {g['ayni_an_max']} · son {g['son'] or 'bekliyor'}")
        for x in g["s"]:
            print(f"   {x['t'][6:]} {x['dk']:3d}' {x['sinyal']:9s} iddaa {x['oran']:<6} adil {x['adil']:<6} değer {x['r']:.2f}"
                  + (" ✓" if x["tut"] else " ✗" if x["tut"] is False else "") + (f" · {x['gol']}" if x["gol"] else ""))


if __name__ == "__main__":
    ne = (sys.argv[1:] or ["rapor"])[0]
    calis() if ne == "calis" else tum_yaz() if ne == "tum" else analiz() if ne == "analiz" else eslesme() if ne == "eslesme" else rapor()
