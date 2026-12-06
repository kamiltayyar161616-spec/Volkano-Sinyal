"""06.12 kullanıcı: Pinnacle canlıya geçerken oranları düşürüyor mu? (iddaa'daki açılış düşüşünün Pinnacle karşılığı)
Veri: PC'deki pin_topla.py -> /pin_al -> data/pin_full/{onu,canli}.json (pin_ani.oku ile okunur). Bahis yok, sadece kayıt + rapor.
  Maç öncesi : başlamaya ≤ 20 dk kalan maçların her okumada son oranları (son kayıt = başlamadan önceki son bülten)
  Canlı ilk  : aynı maç (parentId) canlı bültende ilk göründüğü an, dakika ≤ 15 ve skor 0-0 iken (bir kez)
               (06.12: Pinnacle canlı oranı maç başlar başlamaz değil ~7–12. dakikada açıyor; iddaa 0. dk)
  Anahtar    : (devre, tip, yan, seçim, çizgi) — moneyline 1/X/2, spread (handikap), total (alt/üst), team_total
  python3 pin_gecis.py calis | rapor"""
import json, os, sqlite3, sys, time
from datetime import datetime, timedelta, timezone
from statistics import mean, median

KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
import pin_ani as P

DB = os.path.join(KOK, "data", "pin_gecis.db")
TR = timezone(timedelta(hours=3))
ONCE_DK, DK_MAX = 20, 15          # 06.12 kullanıcı: Pinnacle canlıyı ~7–12. dk açıyor -> ilk canlı oran 15. dk'ya kadar (skor 0-0)


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS m (pid INTEGER PRIMARY KEY, mac TEXT, lig TEXT, bas INTEGER,
                 on_t INTEGER, on_o TEXT, cn_t INTEGER, cn_dk REAL, cn_o TEXT, durum TEXT, h INTEGER, a INTEGER)""")
    for k in ("ih INTEGER", "ia INTEGER", "idd_iid INTEGER", "idd TEXT"):
        try:
            c.execute(f"ALTER TABLE m ADD COLUMN {k}")
        except sqlite3.OperationalError:
            pass
    return c


def _k(key):
    _, per, tip, yan, des, L = key
    return f"{per}|{tip}|{yan}|{des}|{'' if L is None else f'{L:g}'}"


def onu_tur(c, son):
    f = os.path.join(P.KAYNAK, "onu.json")
    if not os.path.exists(f) or os.path.getmtime(f) == son.get("onu"):
        return 0
    son["onu"] = os.path.getmtime(f)
    try:
        alindi, M, O = P.oku("onu")
    except Exception as e:
        log("onu okunamadı", e); return 0
    now = time.time()
    n = 0
    for mid, b in M.items():
        if not b.get("bas") or not (now < b["bas"] <= now + ONCE_DK * 60):
            continue
        oj = {_k(k): v for k, v in O.items() if k[0] == mid}
        if not oj:
            continue
        c.execute("""INSERT INTO m (pid, mac, lig, bas, on_t, on_o, durum) VALUES (?,?,?,?,?,?,'once')
                     ON CONFLICT(pid) DO UPDATE SET on_t=excluded.on_t, on_o=excluded.on_o WHERE cn_t IS NULL""",
                  (b["pid"], b["mac"], b["lig"], int(b["bas"]), int(alindi), json.dumps(oj)))
        n += 1
    c.commit()
    return n


def canli_tur(c, son):
    f = os.path.join(P.KAYNAK, "canli.json")
    if not os.path.exists(f) or os.path.getmtime(f) == son.get("canli"):
        return 0
    son["canli"] = os.path.getmtime(f)
    bekle = {r[0]: r[1] for r in c.execute("SELECT pid, bas FROM m WHERE cn_t IS NULL AND durum='once'")}
    if not bekle:
        return 0
    try:
        alindi, M, O = P.oku("canli")
    except Exception as e:
        log("canli okunamadı", e); return 0
    n = 0
    for mid, b in M.items():
        if b["pid"] not in bekle:
            continue
        sk = b.get("skor") or (0, 0)
        dk = b.get("dk")
        if dk is None:
            dk = max(0.0, (alindi - bekle[b["pid"]]) / 60)
        if sk[0] or sk[1] or dk > DK_MAX:
            c.execute("UPDATE m SET durum=? WHERE pid=?", (f"atlandı ({dk:.0f}' {sk[0]}-{sk[1]})", b["pid"]))
            continue
        oj = {_k(k): v for k, v in O.items() if k[0] == mid}
        if not any(k.startswith("0|moneyline") for k in oj):
            continue
        c.execute("UPDATE m SET cn_t=?, cn_dk=?, cn_o=?, durum='canli' WHERE pid=?", (int(alindi), dk, json.dumps(oj), b["pid"]))
        _idd_yaz(c, b["pid"], b["mac"], bekle[b["pid"]], oj)
        n += 1
    c.execute("UPDATE m SET durum='canlı yok' WHERE cn_t IS NULL AND durum='once' AND bas < ?", (int(time.time()) - (DK_MAX + 5) * 60,))
    c.commit()
    return n


def _idd_yaz(c, pid, mac, bas, oj):
    """07.12 kullanıcı: Pinnacle canlı ilk oranının alındığı AN, aynı maçın iddaa canlı oranları (MS + maç Alt/Üst).
    Pinnacle Asya çizgisi iddaa'nın en yakın x.5 çizgisine eşlenir (pin_ani.idd_pazar). Kayıt: {pin_anahtar: [st, sov, seçenek, oran]}"""
    try:
        iid = P.idd_esle("canli", mac, bas)
        if not iid:
            return
        O, kapali = P.idd_oranlar(iid)
        M = {}
        for k in oj:
            per, tip, yan, des, L = k.split("|")
            m = P.idd_pazar("canli", int(per), tip, yan, des, float(L) if L else None)
            if m and O.get(m) and (m[0], m[1]) not in kapali:
                M[k] = [m[0], m[1], m[2], O[m]]
        c.execute("UPDATE m SET idd_iid=?, idd=? WHERE pid=?", (iid, json.dumps(M, ensure_ascii=False), pid))
    except Exception as e:
        log("iddaa eşleşme hatası", mac, type(e).__name__, str(e)[:120])


_IDD_ST = {"4": "1", "14": "101"}                       # canlı kod -> sonuç fonksiyonu (iddaa_ani.ONU) kodu


def _idd_getiri(im, son):
    """iddaa kaydı [st, sov, seçenek, oran] + son (h, a, ih, ia) -> 1 birimin geri dönüşü"""
    import iddaa_ani as IA
    st, sov, sec, o = im
    try:
        w = IA.ONU[_IDD_ST[st]][1](son[2] or 0, son[3] or 0, son[0], son[1], float(sov) if sov else None, sec)
    except Exception:
        return None
    return None if w is None else (o if w else 0.0)


def sonuc_tur(c):
    try:
        from iddaa_ani import goaloo_sonuc
    except Exception:
        return
    for pid, mac, bas in c.execute("SELECT pid, mac, bas FROM m WHERE cn_t IS NOT NULL AND h IS NULL AND bas < ?",
                                   (int(time.time()) - 2 * 3600,)).fetchall():
        try:
            r = goaloo_sonuc(mac, bas)
        except Exception:
            r = None
        if r and r[0] is not None:
            c.execute("UPDATE m SET h=?, a=?, ih=?, ia=? WHERE pid=?", (r[0], r[1], r[2], r[3], pid))
    c.commit()


def calis():
    c = db()
    log(f"PİNNACLE GEÇİŞ kaydı başladı · maç öncesi son -> canlı ilk (dk ≤ {DK_MAX}, 0-0) · veri: PC pin_topla")
    # 06.12: kural 3 -> 15 dk; hâlâ penceresi açık olan 0-0 'atlandı' maçlar tekrar beklemeye
    c.execute("UPDATE m SET durum='once' WHERE cn_t IS NULL AND durum LIKE 'atlandı (%'' 0-0)' AND bas > ?", (int(time.time()) - DK_MAX * 60,))
    c.commit()
    son, s_son = {}, 0
    while True:
        try:
            a = onu_tur(c, son)
            b = canli_tur(c, son)
            if a or b:
                log(f"maç öncesi {a} maç · canlı ilk {b} maç")
            if time.time() - s_son > 900:
                sonuc_tur(c); s_son = time.time()
        except Exception as ex:
            log("HATA", type(ex).__name__, str(ex)[:200]); time.sleep(10)
        time.sleep(10)


# ---------------------------------------------------------------- SAHA sekmesi (06.12 kullanıcı: her oran, düşen + yükselen)
def _sonuc(g, oran):
    """getiri -> işaret: ✓ kazandı · ½✓ yarım kazanç · ↺ iade · ½✗ yarım kayıp · ✗ kaybetti"""
    if g is None:
        return None
    if g >= oran - 1e-6:
        return "ok"
    if g > 1 + 1e-6:
        return "yk"
    if abs(g - 1) <= 1e-6:
        return "iade"
    if g > 1e-6:
        return "yy"
    return "no"


def _kart(pid, mac, lig, bas, cn_dk, oo, co, son=None, ij=None):
    O, C = json.loads(oo or "{}"), json.loads(co or "{}")
    I = json.loads(ij or "{}")
    bitti = bool(son and son[0] is not None)
    def iek(x, k):                                       # 07.12: aynı andaki iddaa oranı + iddaa oranıyla getiri
        im = I.get(k)
        if not im:
            return x
        x["idd"] = im[3]; x["idd_sec"] = ("X" if im[2] == "0" else im[2]) + (f" {im[1]}" if im[1] else ""); x["pid"] = pid
        x["ig"] = _idd_getiri(im, son) if bitti else None
        return x
    ms, dus, yuk = [], [], []
    for k, v in O.items():
        cv = C.get(k)
        if not cv:
            continue
        per, tip, yan, des, L = k.split("|")
        per = int(per); Lf = float(L) if L else None
        w = None
        if son and son[0] is not None:
            try:
                w = _sonuc(P.getiri(per, tip, yan, des, Lf, v, *son), v)
            except Exception:
                w = None
        x = {"pazar": P.pazar_ad(per, tip, yan), "sec": P.sec_ad(tip, des, Lf) if tip != "moneyline" else P.SEC.get(des, des),
             "once": v, "canli": cv, "dus": round(100 * (v - cv) / v, 1), "w": w,
             "g": None if w is None else P.getiri(per, tip, yan, des, Lf, cv, *son)}
        iek(x, k)
        if per == 0 and tip == "moneyline":
            continue                                     # MS aşağıda sabit 1/X/2
        if x["dus"] >= 0.5:
            dus.append(x)
        elif x["dus"] <= -0.5:
            yuk.append(x)
    for des, ad in (("home", "1"), ("draw", "X"), ("away", "2")):            # 06.12 kullanıcı: her kartta sabit 1 · X · 2
        v, cv = O.get(f"0|moneyline||{des}|"), C.get(f"0|moneyline||{des}|")
        w = None
        if son and son[0] is not None and (v or cv):
            try:
                w = _sonuc(P.getiri(0, "moneyline", "", des, None, v or cv, *son), v or cv)
            except Exception:
                w = None
        ms.append(iek({"pazar": "MS", "sec": ad, "once": v, "canli": cv, "dus": round(100 * (v - cv) / v, 1) if v and cv else None, "w": w,
                       "g": None if w is None or not cv else P.getiri(0, "moneyline", "", des, None, cv, *son)}, f"0|moneyline||{des}|"))
    dus.sort(key=lambda x: -x["dus"]); yuk.sort(key=lambda x: x["dus"])
    tum = [x for x in ms if x["dus"] is not None and x["dus"] >= 0.5] + dus
    tumy = [x for x in ms if x["dus"] is not None and x["dus"] <= -0.5] + yuk
    if not any(x["once"] for x in ms) and not dus and not yuk:
        return None
    msa = [x for x in ms if x["once"]]
    fav = min(msa, key=lambda x: x["once"])["sec"] if len(msa) == 3 else None
    en = max(tum, key=lambda x: x["dus"]) if tum else None
    eny = min(tumy, key=lambda x: x["dus"]) if tumy else None
    m0 = sum(1 / x["once"] for x in ms) - 1 if all(x["once"] for x in ms) else None
    m1 = sum(1 / x["canli"] for x in ms) - 1 if all(x["canli"] for x in ms) else None
    return {"mac": mac, "lig": lig or "", "saat": datetime.fromtimestamp(bas, TR).strftime("%d.%m %H:%M"), "dk": cn_dk,
            "skor": f"{son[0]}-{son[1]}" if son and son[0] is not None else None,
            "iy": f"İY {son[2]}-{son[3]}" if son and son[2] is not None else None, "bitti": bool(son and son[0] is not None),
            "ms": ms, "dus": dus, "yuk": yuk, "fav": fav, "en": en, "eny": eny, "en_dus": en["dus"] if en else 0,
            "marj0": round(100 * m0, 2) if m0 is not None else None, "marj1": round(100 * m1, 2) if m1 is not None else None,
            "n_dus": len(tum), "n_yuk": len(tumy)}


def canli_liste(saat=3, bit_saat=24):
    """SAHA 'Pin Açılış' sekmesi: M = canlıya geçmiş maçlar, B = biten maçlar (✓/✗). Maç öncesi gösterilmez."""
    if not os.path.exists(DB):
        return {"M": [], "B": [], "mac": 0, "n": 0, "ny": 0, "oz": {}, "veri": None}
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
    try:
        cols = {r[1] for r in c.execute("PRAGMA table_info(m)")}
        ext = ", ih, ia" if "ih" in cols else ", NULL, NULL"
        ix = ", idd" if "idd" in cols else ", NULL"
        now = int(time.time())
        R = c.execute(f"SELECT pid, mac, lig, bas, cn_dk, on_o, cn_o{ix} FROM m WHERE cn_o IS NOT NULL AND h IS NULL AND bas > ?",
                      (now - saat * 3600,)).fetchall()
        RB = c.execute(f"SELECT pid, mac, lig, bas, cn_dk, on_o, cn_o, h, a{ext}{ix} FROM m WHERE cn_o IS NOT NULL AND h IS NOT NULL AND bas > ?",
                       (now - bit_saat * 3600,)).fetchall()
    finally:
        c.close()
    M = [k for k in (_kart(*r[:7], None, r[7]) for r in R) if k]
    B = [k for k in (_kart(*r[:7], r[7:11], r[11]) for r in RB) if k]
    M.sort(key=lambda m: -m["en_dus"]); B.sort(key=lambda m: -m["en_dus"])
    def say(X):
        X = [x for x in X if x and x["w"] is not None]
        return len(X), sum(1 for x in X if x["w"] in ("ok", "yk"))
    oz = {}
    oz["en_n"], oz["en_w"] = say([m["en"] for m in B])
    oz["eny_n"], oz["eny_w"] = say([m["eny"] for m in B])
    oz["d_n"], oz["d_w"] = say([x for m in B for x in m["dus"]] + [x for m in B for x in m["ms"] if x["dus"] is not None and x["dus"] >= 0.5])
    oz["y_n"], oz["y_w"] = say([x for m in B for x in m["yuk"]] + [x for m in B for x in m["ms"] if x["dus"] is not None and x["dus"] <= -0.5])
    f = os.path.join(P.KAYNAK, "canli.json")
    veri = int(time.time() - os.path.getmtime(f)) if os.path.exists(f) else None
    panel = _panel(B, lambda x: x.get("g"))
    # 07.12 kullanıcı: Pinnacle hareketi -> iddaa oranıyla oynansaydı (aynı seçenek, Pinnacle canlı oranının alındığı an)
    hep = lambda m: [x for x in m["ms"] if x["dus"] is not None] + m["dus"] + m["yuk"]
    def ig(ad, X):
        T = {}
        for x in X:                                      # aynı maçta aynı iddaa bahsine düşen Pinnacle çizgileri tek sayılır
            if x.get("ig") is not None:
                T.setdefault((x["pid"], x["pazar"], x["idd_sec"]), x)
        X = list(T.values())
        n = len(X)
        if not n:
            return {"ad": ad, "n": 0}
        kaz = sum(1 for x in X if x["ig"] > 1); net = sum(x["ig"] for x in X) - n
        return {"ad": ad, "n": n, "kaz": kaz, "kay": n - kaz, "iade": 0, "yuz": round(100 * kaz / n), "roi": round(100 * net / n, 1),
                "net": round(net, 2), "ort": round(sum(x["idd"] for x in X) / n, 2)}
    Xd = [x for m in B for x in hep(m)]
    panel_idd = [r for r in (
        ig("Pin %15+ düşürdü → iddaa", [x for x in Xd if x["dus"] >= 15]),
        ig("Pin %8–15 düşürdü → iddaa", [x for x in Xd if 8 <= x["dus"] < 15]),
        ig("Pin %3–8 düşürdü → iddaa", [x for x in Xd if 3 <= x["dus"] < 8]),
        ig("Pin sabit (±%3) → iddaa", [x for x in Xd if -3 < x["dus"] < 3]),
        ig("Pin %3–15 yükseltti → iddaa", [x for x in Xd if -15 < x["dus"] <= -3]),
        ig("Pin %15+ yükseltti → iddaa", [x for x in Xd if x["dus"] <= -15]),
        ig("Maçta en çok düşen → iddaa", [m["en"] for m in B if m["en"]]),
        ig("MS · Pin düşürdü → iddaa", [x for m in B for x in m["ms"] if x["dus"] is not None and x["dus"] >= 3]),
        ig("Alt/Üst · Pin düşürdü → iddaa", [x for m in B for x in m["dus"] if x["pazar"] == "Alt/Üst" and x["dus"] >= 3])) if r["n"]]
    return {"M": M, "B": B, "oz": oz, "panel": panel, "panel_idd": panel_idd, "mac": len(R), "n": sum(m["n_dus"] for m in M), "ny": sum(m["n_yuk"] for m in M), "veri": veri}


def _panel(B, getiri_fn):
    """Bitenler paneli: grup -> oynanan, kazandı, kaybetti, başarı %, ROI (1 birim, CANLI oranla — oynanabilir fiyat).
    getiri_fn(x) -> 1 birimin geri dönüşü (oran / 1 iade / yarım / 0) ya da None"""
    def grup(ad, X):
        X = [x for x in X if x and x.get("canli")]
        G = [(x, getiri_fn(x)) for x in X]
        G = [(x, g) for x, g in G if g is not None]
        n = len(G)
        if not n:
            return {"ad": ad, "n": 0}
        kaz = sum(1 for x, g in G if g > 1 + 1e-6)
        kay = sum(1 for x, g in G if g < 1 - 1e-6)
        net = sum(g for x, g in G) - n
        return {"ad": ad, "n": n, "kaz": kaz, "kay": kay, "iade": n - kaz - kay,
                "yuz": round(100 * kaz / max(1, kaz + kay)), "roi": round(100 * net / n, 1), "net": round(net, 2),
                "ort": round(sum(x["canli"] for x, g in G) / n, 2)}
    ms = lambda m: [x for x in m["ms"] if x["dus"] is not None]
    fav = lambda m: next((x for x in ms(m) if x["sec"] == m["fav"]), None)
    hep = lambda m: ms(m) + m.get("dus", m.get("diger", [])) + m["yuk"]
    R = [grup("Maçta EN ÇOK düşen", [m["en"] for m in B]),
         grup("Maçta EN ÇOK yükselen", [m["eny"] for m in B]),
         grup("MS · düşen taraf", [x for m in B for x in ms(m) if x["dus"] > 0]),
         grup("MS · yükselen taraf", [x for m in B for x in ms(m) if x["dus"] < 0]),
         grup("MS · favori (★)", [fav(m) for m in B]),
         grup("MS · favori düştüyse", [fav(m) for m in B if fav(m) and fav(m)["dus"] > 0]),
         grup("Bütün düşenler", [x for m in B for x in hep(m) if x["dus"] > 0]),
         grup("Bütün yükselenler", [x for m in B for x in hep(m) if x["dus"] < 0]),
         grup("Düşüş %3–8", [x for m in B for x in hep(m) if 3 <= x["dus"] < 8]),
         grup("Düşüş %8–15", [x for m in B for x in hep(m) if 8 <= x["dus"] < 15]),
         grup("Düşüş %15+", [x for m in B for x in hep(m) if x["dus"] >= 15])]
    pz = sorted({x["pazar"].split(" ")[0] if x["pazar"].startswith("Alt/Üst") else x["pazar"] for m in B for x in hep(m)})
    for p in pz:
        if p == "MS":
            continue
        R.append(grup(f"{p} · düşenler", [x for m in B for x in hep(m) if x["dus"] > 0 and (x["pazar"] == p or x["pazar"].startswith(p + " "))]))
    return [r for r in R if r["n"]]


# ---------------------------------------------------------------- rapor
def _ana(O, tip, per=0):
    """bir maçta tip için ana çizgi: iki tarafın oranları birbirine en yakın çizgi"""
    G = {}
    for k, v in O.items():
        p, t, yan, des, L = k.split("|")
        if int(p) != per or t != tip:
            continue
        G.setdefault(L, {})[des] = v
    G = {L: s for L, s in G.items() if len(s) >= 2}
    if not G:
        return None, None
    L = min(G, key=lambda L: abs(list(G[L].values())[0] - list(G[L].values())[1]) if len(G[L]) == 2 else 9)
    return L, G[L]


def rapor():
    c = db()
    print("durum:", dict(c.execute("SELECT durum, COUNT(*) FROM m GROUP BY durum").fetchall()))
    R = c.execute("SELECT mac, on_o, cn_o, on_t, cn_t, cn_dk, bas FROM m WHERE cn_o IS NOT NULL").fetchall()
    if not R:
        print("henüz canlıya geçiş kaydı yok"); return
    print(f"{len(R)} maç · maç öncesi son bülten ile canlı ilk okuma arası medyan {median((r[4] - r[3]) / 60 for r in R):.1f} dk"
          f" · canlı ilk dakika medyan {median(r[5] for r in R):.1f}")
    for tip, ad in (("moneyline", "MAÇ SONUCU 1/X/2"), ("total", "ALT/ÜST (ana çizgi)"), ("spread", "HANDİKAP (ana çizgi)")):
        mj0, mj1, deg, fav, ikisi, kay, n = [], [], {}, [], 0, 0, 0
        for mac, oo, co, *_ in R:
            O, C = json.loads(oo), json.loads(co)
            if tip == "moneyline":
                a = {k.split("|")[3]: v for k, v in O.items() if k.startswith("0|moneyline")}
                b = {k.split("|")[3]: v for k, v in C.items() if k.startswith("0|moneyline")}
                L0 = L1 = ""
            else:
                L0, a = _ana(O, tip)
                L1, _ = _ana(C, tip)
                if L0 is None:
                    continue
                b = {k.split("|")[3]: v for k, v in C.items() if k.startswith(f"0|{tip}|") and k.split("|")[4] == L0}
                if L1 != L0:
                    kay += 1
            if not a or set(a) != set(b) or len(a) < 2:
                continue
            n += 1
            mj0.append(sum(1 / v for v in a.values()) - 1); mj1.append(sum(1 / v for v in b.values()) - 1)
            for s in a:
                deg.setdefault(s, []).append((b[s] - a[s]) / a[s])
            f = min(a, key=a.get)
            fav.append((b[f] - a[f]) / a[f])
            ikisi += all(b[s] < a[s] - 0.005 for s in a)
        if not n:
            continue
        print(f"\n== {ad}: {n} maç" + (f" · ana çizgisi kayan {kay}" if tip != "moneyline" else ""))
        print(f"   marj: maç öncesi %{100 * mean(mj0):.2f} -> canlı ilk %{100 * mean(mj1):.2f} (fark {100 * (mean(mj1) - mean(mj0)):+.2f} puan)")
        for s, d in sorted(deg.items()):
            print(f"   {P.SEC.get(s, s):<4} ort değişim %{100 * mean(d):+.2f} · düşen %{round(100 * sum(1 for x in d if x < -0.005) / len(d))}"
                  f" · yükselen %{round(100 * sum(1 for x in d if x > 0.005) / len(d))}")
        print(f"   maç öncesi FAVORİ: ort değişim %{100 * mean(fav):+.2f} · bütün seçenekleri BİRDEN düşen maç %{round(100 * ikisi / n)}")


if __name__ == "__main__":
    {"calis": calis, "rapor": rapor}.get(sys.argv[1] if len(sys.argv) > 1 else "rapor", rapor)()
