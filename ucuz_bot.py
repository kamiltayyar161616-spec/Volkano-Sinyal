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


def liste_yaz():
    now = time.time()
    for k in [k for k, v in _liste.items() if now - v["t"] > 180]:
        del _liste[k]
    tmp = LISTE + ".tmp"
    json.dump({"at": int(now), "liste": sorted(_liste.values(), key=lambda v: v["r"])}, open(tmp, "w"), ensure_ascii=False)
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


def tur(c):
    son = {}
    for x in oku_tt():
        k = (x["iid"], str(x["st"]), str(x.get("sov")), str(x["n"]))
        if k not in son or x["t"] > son[k]["t"]:
            son[k] = x
    yeni = 0
    for x in son.values():
        mid, iid = int(x["mid"]), int(x["iid"]); g1, g2 = int(x["g1"]), int(x["g2"]); st, nn, od = str(x["st"]), str(x["n"]).strip(), float(x["odd"])
        try:
            dk = float(x["dk"])
        except (TypeError, ValueError, KeyError):
            continue
        if dk > DK_MAX or od <= 1:
            continue
        if st == "4" and nn in ("1", "0", "2") and MS_AKTIF:
            H, _ = pin(mid)
            L = [r for r in H if (r[5], r[6]) == (g1, g2)]
            if not L:
                continue
            r0 = L[-1]; iv = [1 / v for v in r0[2:5]]; p = iv[("1", "0", "2").index(nn)] / sum(iv)
            sinyal, cz_s = f"MS {'X' if nn == '0' else nn}", None
        elif st == "14" and nn in ("Üst", "Alt") and x.get("sov") not in (None, "None", ""):
            cz_s = float(x["sov"])
            if cz_s <= g1 + g2:
                continue
            _, O = pin(mid)
            L = [o for o in O if (o[4], o[5]) == (g1, g2)]
            if not L:
                continue
            o = L[-1]
            try:
                pu = 1 / PC._ust_adil(cz_s, g1 + g2, PC._lam(o[1], g1 + g2, o[2], o[3]))
            except Exception:
                continue
            p = pu if nn == "Üst" else 1 - pu
            sinyal = f"{nn} {cz_s:g}"
        else:
            continue
        if not 0.02 <= p <= 0.98:
            continue
        r = od * p
        if st == "4":
            ivs = [q / sum(iv) for q in iv]
        else:
            lam_ = PC._lam(o[1], g1 + g2, o[2], o[3])
        if r > ESIK:
            continue
        mac = ad(mid)
        if st == "14":
            CZ = iddaa_cizgiler(iid)
            g = g1 + g2
            hedef = max(cz_s - 2, g + 0.5) if nn == "Üst" else None
            cizgiler = [{"c": L, "ust": u, "alt": a_} for L, (u, a_) in sorted(CZ.items()) if L > g]
            try:
                c.execute("INSERT INTO iz VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)", (f"{iid}|{sinyal}|{g1}-{g2}", int(time.time()), iid, mac, dk, g1, g2, sinyal, cz_s,
                          od, round(1 / p, 2), round(r, 3), json.dumps({str(L): u for L, (u, a_) in CZ.items()})))
            except sqlite3.IntegrityError:
                pass
            _liste[f"{iid}|{sinyal}"] = {"t": int(time.time()), "mac": mac, "dk": int(dk), "skor": f"{g1}-{g2}", "sinyal": sinyal, "oran": od,
                                         "adil": round(1 / p, 2), "r": round(r, 3), "oneri": (f"Üst {hedef:g}" if hedef is not None else None),
                                         "oneri_oran": (CZ.get(hedef) or (None, None))[0] if hedef is not None else None, "cizgiler": cizgiler}
        if not KUPON_AKTIF:
            continue
        oyna = []
        if sinyal == "MS 2":
            oyna = [("MS", "MS 1", "4", None, "1")]
        elif sinyal == "MS 1":
            oyna = [("MS", "MS 2", "4", None, "2")]
        elif sinyal.startswith("Üst"):
            for fark, tr_ in ((2, "Ü-2"), (3, "Ü-3")):
                hd = max(cz_s - fark, g1 + g2 + 0.5)
                if hd < cz_s and not any(z[3] == hd for z in oyna):
                    oyna.append((tr_, f"Üst {hd:g}", "14", hd, "Üst"))
        gkey = f"{iid}|{sinyal}|{g1}-{g2}"
        if not oyna:
            try:
                c.execute("INSERT INTO gozlem VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (gkey, int(time.time()), iid, mac, dk, g1, g2, sinyal, od, round(1 / p, 2), round(r, 3), "kural yok (MS X / Alt)"))
            except sqlite3.IntegrityError:
                pass
            continue
        for tur_, bahis, st2, cz2, n2 in oyna:
            key = f"{iid}|{bahis}|{g1}-{g2}|{tur_}"
            if c.execute("SELECT 1 FROM kupon WHERE key=?", (key,)).fetchone():
                continue
            o2 = iddaa_oran(iid, st2, cz2, n2)
            try:
                po = ivs[0 if n2 == "1" else 2] if st2 == "4" else 1 / PC._ust_adil(cz2, g1 + g2, lam_)
            except Exception:
                po = None
            if not o2 or o2 < MIN_ORAN:
                try:
                    c.execute("INSERT INTO gozlem VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (key, int(time.time()), iid, mac, dk, g1, g2, sinyal, od, round(1 / p, 2), round(r, 3),
                                                                                     f"{bahis} oranı yok/kapalı" if not o2 else f"{bahis} oranı {o2} < {MIN_ORAN}"))
                except sqlite3.IntegrityError:
                    pass
                continue
            c.execute("INSERT INTO kupon VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL,NULL,?,?)",
                      (key, int(time.time()), iid, mid, mac, dk, g1, g2, sinyal, od, round(1 / p, 2), round(r, 3), tur_, bahis, cz2, o2, TUTAR,
                       round(1 / po, 2) if po else None, round(o2 * po, 3) if po else None))
            yeni += 1
            log(f"SANAL KUPON [{tur_}] {mac} | {dk:.0f}' {g1}-{g2} | sinyal: {sinyal} iddaa {od} · Pinnacle adil {1 / p:.2f} (r {r:.2f}) -> {bahis} @ {o2}"
                + (f" (adil {1 / po:.2f}, değer {o2 * po:.2f})" if po else "") + f" · {TUTAR:.0f} TL")
    c.commit()
    try:
        liste_yaz()
    except Exception as ex:
        log("liste yazılamadı", ex)
    return len(son), yeni


def sonuclandir(c):
    import iddaa_skor
    for key, iid, bahis, cz in c.execute("SELECT key, iid, bahis, cizgi FROM kupon WHERE kaz IS NULL AND t < ?", (int(time.time()) - 1800,)).fetchall():
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        if not r or r[0] is None:
            continue
        h, a = r[0], r[1]
        w = (h > a) if bahis == "MS 1" else (a > h) if bahis == "MS 2" else (h + a > cz)
        c.execute("UPDATE kupon SET h=?, a=?, kaz=? WHERE key=?", (h, a, int(w), key))
    c.commit()


OZET = os.path.join(KOK, "data", "ucuz_ozet.json")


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
    bek = c.execute("SELECT key, iid, t FROM iz WHERE h IS NULL AND t < ?", (int(time.time()) - 1800,)).fetchall()
    gsz = c.execute("SELECT key, iid, t, g1, g2 FROM iz WHERE gol_sn IS NULL").fetchall()
    MID, SK = tt_tara({r[1] for r in bek} | {r[1] for r in gsz})
    for key, iid, t in bek:
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        if (not r or r[0] is None) and MID.get(iid) and time.time() - t > 3 * 3600:
            try:
                r = CM._m7_sonuc(MID[iid])                     # 29.11: iddaa sonucu yoksa 7M
            except Exception:
                r = None
        if r and r[0] is not None:
            c.execute("UPDATE iz SET h=?, a=? WHERE key=?", (r[0], r[1], key))
    for key, iid, t, g1, g2 in gsz:                           # 29.11: sinyalden sonra iddaa'da skor kaç sn sonra değişti (gol)
        L = SK.get(iid)
        if not L:
            continue
        gs = next((tt for tt, g in L if tt > t and g != g1 + g2), None)
        if gs is not None:
            c.execute("UPDATE iz SET gol_sn=? WHERE key=?", (int(gs - t), key))
        elif time.time() - t > 3 * 3600:
            c.execute("UPDATE iz SET gol_sn=-1 WHERE key=?", (key,))   # gol gelmedi
    c.commit()
    VAR = ("sinyal çizgisi", "Üst L-1", "Üst L-2", "Üst L-3", "skor +1 gol")
    BAND = ("0-30'", "30-60'", "60-70'", "70-80'", "80'+")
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
        bd = "0-30'" if dk < 30 else "30-60'" if dk < 60 else "60-70'" if dk < 70 else "70-80'" if dk < 80 else "80'+"
        sat = {"t": datetime.fromtimestamp(t, TR).strftime("%d.%m %H:%M"), "mac": mac, "dk": int(dk), "skor": f"{g1}-{g2}", "sinyal": sinyal,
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
    out = {"at": int(time.time()), "sinyal": n_s, "biten": n_b, "var": list(VAR), "band": list(BAND) + ["TOPLAM"], "tum": TUM,
           "tum_n": sum(len(g["s"]) for g in TUM),
           "tablo": [[hc(T[(v, b)]) for b in BAND + ("TOPLAM",)] for v in VAR], "son": SON[-40:][::-1]}
    json.dump(out, open(OZET + ".tmp", "w"), ensure_ascii=False); os.replace(OZET + ".tmp", OZET)
    return out


def tum(c):
    """Bütün sinyaller: maç+skor grupları; her grupta kaçıncı dakikada hangi çizgiler ucuz göründü, aynı anda kaç sinyal, sonuç"""
    G = {}
    for t, iid, mac, dk, g1, g2, sinyal, cz, oran, adil, r, h, a, gsn in c.execute(
            "SELECT t, iid, mac, dk, g1, g2, sinyal, cz, oran, adil, r, h, a, gol_sn FROM iz ORDER BY t"):
        G.setdefault((iid, g1, g2), {"mac": mac, "skor": f"{g1}-{g2}", "son": f"{h}-{a}" if h is not None else None, "s": []})["s"].append(
            {"t": datetime.fromtimestamp(t, TR).strftime("%d.%m %H:%M:%S"), "ts": t, "dk": int(dk), "sinyal": sinyal, "cz": cz, "oran": oran, "adil": adil, "r": r,
             "gol": (None if gsn is None else "gol yok" if gsn < 0 else f"gol +{gsn} sn"),
             "tut": (h + a > cz) if h is not None and cz is not None and sinyal.startswith("Üst") else
                    (h + a < cz) if h is not None and cz is not None and sinyal.startswith("Alt") else None})
    out = []
    for k, g in G.items():
        anlar = {}
        for x in g["s"]:
            anlar.setdefault(x["ts"] // 60, []).append(x)
        g["ayni_an_max"] = max(len(v) for v in anlar.values())
        g["ilk_dk"] = g["s"][0]["dk"]; g["t"] = g["s"][0]["t"]
        out.append(g)
    out.sort(key=lambda g: g["s"][0]["ts"], reverse=True)
    return out


def calis():
    c = db()
    log(f"UCUZ ALT/ÜST LİSTESİ başladı · SAHA /ucuz · r ≤ {ESIK} · kupon yok")
    n, son_s = 0, 0
    while True:
        t0 = time.time()
        try:
            a, k = tur(c); n += 1
            if n % 20 == 1:
                log(f"iddaa kaydı {a} · yeni sanal kupon {k}")
            if time.time() - son_s > 600:
                sonuclandir(c); ozet(c); son_s = time.time()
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
    calis() if ne == "calis" else tum_yaz() if ne == "tum" else rapor()
