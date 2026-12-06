"""06.12 kullanıcı: iddaa MAÇ ÖNCESİ son oran -> CANLIYA geçtiği ilk oran (dakika 0, skor 0-0) farkı.
Soru: iddaa canlıya geçince oranları yüzde kaç düşürüyor? Kazanmasını muhtemel gördüğü tarafı normalden fazla mı düşürüyor? Sonuç ne oluyor?
Sadece kayıt + rapor; bahis/kupon yok.
  Maç öncesi : başlamaya 15 dk kala -> 1 dk arayla bütün açık pazarlar (son kayıt = başlamadan önceki son oran)
  Canlı ilk  : maç canlı listede görününce, dakika ≤ 3 ve skor 0-0 iken ilk açık MS oranlarının olduğu an (bir kez)
  Sonuç      : iddaa_skor (bitmiş maç: MS + İY skoru)
Pazar eşleşmesi (maç öncesi kod -> canlı kod): MS 1->4 · Alt/Üst 101->14 · KG 89->131 · Tek/Çift 91->136 (iddaa_ani.CANLI ile aynı)
  python3 acilis.py calis     (servis)
  python3 acilis.py rapor     (sonuçlar)"""
import json, os, sqlite3, sys, time
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
import iddaa_ani as IA

DB = os.path.join(KOK, "data", "acilis.db")
TR = timezone(timedelta(hours=3))
ONCE_DK = 15                    # başlamaya bu kadar kala maç öncesi oranını izlemeye başla
CANLI_DK_MAX = 3                # 06.12 kullanıcı: canlı ilk oran 0–3. dk arası (daha geç alınmaz)
ESLE = {"1": "4", "101": "14", "89": "131", "91": "136"}
AD = {"1": "MS", "101": "Alt/Üst", "89": "KG", "91": "Tek/Çift"}


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS m (iid INTEGER PRIMARY KEY, mac TEXT, lig TEXT, bas INTEGER,
                 on_t INTEGER, on_o TEXT, cn_t INTEGER, cn_dk REAL, cn_o TEXT, durum TEXT,
                 h INTEGER, a INTEGER, ih INTEGER, ia INTEGER)""")
    return c


def _oran_js(d):
    return json.dumps({"|".join(k): v for k, v in IA.oranlar(d).items()}, ensure_ascii=False)


def _detay(iid):
    try:
        d = IA.SI.get(IA.DETAY.format(iid), timeout=10).json().get("data") or {}
        return (d.get("events") or [d])[0] if isinstance(d, dict) and d.get("events") else d
    except Exception:
        return None


def onu_tur(c):
    now = time.time()
    n = 0
    for e in IA._events_onu():
        b = IA._bas(e)
        if not (now < b <= now + ONCE_DK * 60):
            continue
        d = _detay(e["i"])
        if not d:
            continue
        oj = _oran_js(d)
        if oj == "{}":
            continue
        mac = f"{e.get('hn')} - {e.get('an')}"
        c.execute("""INSERT INTO m (iid, mac, lig, bas, on_t, on_o, durum) VALUES (?,?,?,?,?,?,'once')
                     ON CONFLICT(iid) DO UPDATE SET on_t=excluded.on_t, on_o=excluded.on_o WHERE cn_t IS NULL""",
                  (e["i"], mac, IA.lig_ad(e.get("ci")), int(b), int(time.time()), oj))
        n += 1
        time.sleep(0.15)
    c.commit()
    return n


def canli_tur(c):
    bekle = {r[0] for r in c.execute("SELECT iid FROM m WHERE cn_t IS NULL AND durum='once'")}
    if not bekle:
        return 0
    n = 0
    for e in IA._events():
        if e.get("i") not in bekle:
            continue
        d = _detay(e["i"])
        if not d:
            continue
        g1, g2, dk, var = IA._skor(d)
        if not var:
            continue
        if g1 or g2 or dk > CANLI_DK_MAX:
            c.execute("UPDATE m SET durum=? WHERE iid=?", (f"atlandı ({dk:.0f}' {g1}-{g2})", e["i"]))
            continue
        O = IA.oranlar(d)
        if not any(k[0] == "4" for k in O):            # MS pazarı henüz açılmadı: bir sonraki turda tekrar dene
            continue
        c.execute("UPDATE m SET cn_t=?, cn_dk=?, cn_o=?, durum='canli' WHERE iid=?",
                  (int(time.time()), dk, json.dumps({"|".join(k): v for k, v in O.items()}, ensure_ascii=False), e["i"]))
        n += 1
        time.sleep(0.15)
    # başlayalı 10 dk olup canlı listede hiç görünmeyenler
    c.execute("UPDATE m SET durum='canlı yok' WHERE cn_t IS NULL AND durum='once' AND bas < ?", (int(time.time()) - 600,))
    c.commit()
    return n


def sonuc_tur(c):
    import iddaa_skor
    for iid, in c.execute("SELECT iid FROM m WHERE cn_t IS NOT NULL AND h IS NULL AND bas < ?", (int(time.time()) - 2 * 3600,)).fetchall():
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        if r and r[0] is not None:
            c.execute("UPDATE m SET h=?, a=?, ih=?, ia=? WHERE iid=?", (r[0], r[1], r[2], r[3], iid))
    c.commit()


def calis():
    c = db()
    log("AÇILIŞ ORANI kaydı başladı · maç öncesi son oran -> canlı ilk oran (dk ≤ 3, 0-0)")
    son_onu = son_sonuc = 0
    while True:
        try:
            if time.time() - son_onu >= 60:
                n = onu_tur(c); son_onu = time.time()
                if n:
                    log(f"maç öncesi: {n} maç (≤{ONCE_DK} dk kala)")
            k = canli_tur(c)
            if k:
                log(f"canlı ilk oran: {k} maç")
            if time.time() - son_sonuc >= 900:
                sonuc_tur(c); son_sonuc = time.time()
        except Exception as ex:
            log("HATA", type(ex).__name__, str(ex)[:200]); time.sleep(10)
        time.sleep(15)


# ---------------------------------------------------------------- SAHA sekmesi (06.12 kullanıcı)
def _kart(iid, mac, lig, bas, cn_dk, oo, co, sk, son=None):
    """maç kartı: MS 1/X/2 her zaman, diğer pazarlarda sadece düşenler. son=(h, a, ih, ia) -> her satırda w (tuttu mu)"""
    SIRA = {"MS": 0, "Alt/Üst": 1, "KG": 2, "Tek/Çift": 3}
    O, C = json.loads(oo or "{}"), json.loads(co or "{}")
    ms, diger, yuk = [], [], []
    for k, v in O.items():
        st, sov, sec = k.split("|")
        if st not in ESLE:
            continue
        cv = C.get(f"{ESLE[st]}|{sov}|{sec}")
        if not cv:
            continue
        w = None
        if son and son[0] is not None:
            try:
                w = IA.ONU[st][1](son[2] or 0, son[3] or 0, son[0], son[1], float(sov) if sov else None, sec)
            except Exception:
                w = None
        x = {"pazar": AD[st] + (f" {sov}" if sov else ""), "sec": "X" if st == "1" and sec == "0" else sec,
             "once": v, "canli": cv, "dus": round(100 * (v - cv) / v, 1), "w": w}
        if st == "1":
            continue                                     # MS aşağıda her zaman 1/X/2 olarak kurulur
        if cv < v:
            diger.append(x)
        elif cv > v:
            yuk.append(x)
    # 06.12 kullanıcı: MS her kartta sabit 1 · X · 2 (bir taraf kapalı olsa bile kutusu durur)
    for sec, ad in (("1", "1"), ("0", "X"), ("2", "2")):
        v, cv = O.get(f"1||{sec}"), C.get(f"4||{sec}")
        w = None
        if son and son[0] is not None:
            try:
                w = IA.ONU["1"][1](son[2] or 0, son[3] or 0, son[0], son[1], None, sec)
            except Exception:
                w = None
        ms.append({"pazar": "MS", "sec": ad, "once": v, "canli": cv,
                   "dus": round(100 * (v - cv) / v, 1) if v and cv else None, "w": w})
    diger.sort(key=lambda x: -x["dus"])
    yuk.sort(key=lambda x: x["dus"])                     # en çok yükselen önce (dus en negatif)
    if not any(x["once"] for x in ms) and not diger and not yuk:
        return None
    tum = [x for x in ms if x["dus"] is not None and x["dus"] > 0] + diger
    en = max(tum, key=lambda x: x["dus"]) if tum else None
    tumy = [x for x in ms if x["dus"] is not None and x["dus"] < 0] + yuk
    eny = min(tumy, key=lambda x: x["dus"]) if tumy else None
    msa = [x for x in ms if x["once"]]
    fav = min(msa, key=lambda x: x["once"])["sec"] if len(msa) == 3 else None
    skor = (f"{son[0]}-{son[1]}" if son and son[0] is not None else (f"{sk[0]}-{sk[1]}" if sk and sk[0] is not None else None))
    iy = f"İY {son[2]}-{son[3]}" if son and son[2] is not None else None
    return {"iid": iid, "mac": mac, "lig": lig or "", "saat": datetime.fromtimestamp(bas, TR).strftime("%d.%m %H:%M"),
            "dk": cn_dk, "skor": skor, "iy": iy, "bitti": bool(son and son[0] is not None),
            "ms": ms, "diger": diger, "yuk": yuk, "fav": fav, "en": en, "eny": eny,
            "en_dus": en["dus"] if en else 0, "n_dus": len(tum), "n_yuk": len(tumy)}


def canli_liste(saat=3, bit_saat=24):
    """Açılış sekmesi: M = canlıya geçmiş, sonuçlanmamış maçlar · B = biten maçlar (son bit_saat saat, ✓/✗ ile).
    Maç öncesi aşamadaki maçlar gösterilmez. Kartlar maçtaki en büyük düşüşe göre sıralı."""
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
    now = int(time.time())
    R = c.execute("SELECT iid, mac, lig, bas, cn_dk, on_o, cn_o FROM m WHERE cn_o IS NOT NULL AND h IS NULL AND bas > ?",
                  (now - saat * 3600,)).fetchall()
    RB = c.execute("SELECT iid, mac, lig, bas, cn_dk, on_o, cn_o, h, a, ih, ia FROM m WHERE cn_o IS NOT NULL AND h IS NOT NULL AND bas > ?",
                   (now - bit_saat * 3600,)).fetchall()
    c.close()
    try:
        import iddaa_skor
        SK = {r[0]: (r[3], r[4], r[5]) for r in iddaa_skor.canli()}
    except Exception:
        SK = {}
    M = [k for k in (_kart(*r, SK.get(r[0])) for r in R) if k]
    B = [k for k in (_kart(*r[:7], None, r[7:]) for r in RB) if k]
    M.sort(key=lambda m: -m["en_dus"])
    B.sort(key=lambda m: -m["en_dus"])
    en = [m["en"] for m in B if m["en"] and m["en"]["w"] is not None]
    msd = [x for m in B for x in m["ms"] if x["dus"] is not None and x["dus"] > 0 and x["w"] is not None]
    eny = [m["eny"] for m in B if m["eny"] and m["eny"]["w"] is not None]
    msy = [x for m in B for x in m["ms"] if x["dus"] is not None and x["dus"] < 0 and x["w"] is not None]
    oz = {"en_n": len(en), "en_w": sum(1 for x in en if x["w"]),
          "ms_n": len(msd), "ms_w": sum(1 for x in msd if x["w"]),
          "eny_n": len(eny), "eny_w": sum(1 for x in eny if x["w"]),
          "msy_n": len(msy), "msy_w": sum(1 for x in msy if x["w"])}
    panel = _panel(B, lambda x: None if x["w"] is None else (x["canli"] if x["w"] else 0.0))
    return {"M": M, "B": B, "oz": oz, "panel": panel, "mac": len(R), "n": sum(m["n_dus"] for m in M), "ny": sum(m["n_yuk"] for m in M)}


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
def _cift(c):
    """[(mac, pazar, sov, seçenek, maç öncesi oran, canlı oran, sonuç True/False/None, h, a)]"""
    out = []
    for mac, oo, co, h, a, ih, ia in c.execute("SELECT mac, on_o, cn_o, h, a, ih, ia FROM m WHERE cn_o IS NOT NULL"):
        O, C = json.loads(oo or "{}"), json.loads(co or "{}")
        for k, v in O.items():
            st, sov, sec = k.split("|")
            if st not in ESLE:
                continue
            cv = C.get(f"{ESLE[st]}|{sov}|{sec}")
            if not cv:
                continue
            w = None
            if h is not None:
                try:
                    L = float(sov) if sov else None
                    w = IA.ONU[st][1](ih if ih is not None else 0, ia if ia is not None else 0, h, a, L, sec)
                except Exception:
                    w = None
            out.append((mac, AD[st], sov, sec, v, cv, w, h, a))
    return out


def rapor():
    c = db()
    R = c.execute("SELECT durum, COUNT(*) FROM m GROUP BY durum").fetchall()
    print("maçlar:", dict(R), "· sonuçlanan:", c.execute("SELECT COUNT(*) FROM m WHERE h IS NOT NULL").fetchone()[0])
    P = _cift(c)
    if not P:
        print("henüz eşleşen oran yok"); return
    def ozet(ad, Y):
        if not Y:
            return
        dus = [(v - cv) / v for _, _, _, _, v, cv, _, _, _ in Y]
        S = [y for y in Y if y[6] is not None]
        w = sum(1 for y in S if y[6])
        kar_on = sum((y[4] - 1) if y[6] else -1 for y in S)
        kar_cn = sum((y[5] - 1) if y[6] else -1 for y in S)
        ima = sum(1 / y[4] for y in S) / len(S) if S else 0
        print(f"  {ad:<34} n={len(Y):>4} · ort değişim %{-100 * sum(dus) / len(dus):+.1f}"
              + (f" · sonuçlanan {len(S)} tuttu %{round(100 * w / len(S))} (maç öncesi ima %{round(100 * ima)})"
                 f" · ROI maç öncesi oran %{round(100 * kar_on / len(S)):+d} / canlı oran %{round(100 * kar_cn / len(S)):+d}" if S else ""))
    print("\n== PAZAR / SEÇENEK")
    for p in ("MS", "Alt/Üst", "KG", "Tek/Çift"):
        X = [y for y in P if y[1] == p]
        if p == "Alt/Üst":
            X = [y for y in X if y[2] in ("1.5", "2.5", "3.5")]
            for L in ("1.5", "2.5", "3.5"):
                for s in ("Üst", "Alt"):
                    ozet(f"{p} {L} {s}", [y for y in X if y[2] == L and y[3] == s])
        else:
            for s in sorted({y[3] for y in X}):
                ozet(f"{p} {'X' if s == '0' and p == 'MS' else s}", [y for y in X if y[3] == s])
    print("\n== MS: FAVORİ / ORTA / SÜRPRİZ (maç öncesi oranına göre)")
    M = [y for y in P if y[1] == "MS"]
    for a_, b_, ad in ((1, 1.6, "oran <1.60 (net favori)"), (1.6, 2.2, "1.60–2.20"), (2.2, 3.5, "2.20–3.50"), (3.5, 99, "3.50+ (sürpriz)")):
        ozet(ad, [y for y in M if a_ <= y[4] < b_])
    print("\n== MS: DÜŞÜŞ BÜYÜKLÜĞÜNE GÖRE (canlıya geçerken)")
    for a_, b_, ad in ((-9, -0.03, "yükseldi (+%3+)"), (-0.03, 0.03, "sabit (±%3)"), (0.03, 0.08, "düştü %3–8"), (0.08, 0.15, "düştü %8–15"), (0.15, 9, "düştü %15+")):
        ozet(ad, [y for y in M if a_ <= (y[4] - y[5]) / y[4] < b_])
    print("\n== MS: AYNI MAÇTA EN ÇOK DÜŞEN taraf (1 / X / 2 içinde, maç başına bir)")
    G = {}
    for y in M:
        G.setdefault(y[0], []).append(y)
    en = [max(g, key=lambda y: (y[4] - y[5]) / y[4]) for g in G.values() if len(g) == 3]
    ozet("en çok düşen", en)
    ozet("  bunlardan favori olan", [y for y in en if y[4] == min(z[4] for z in G[y[0]])])
    ozet("  bunlardan favori olmayan", [y for y in en if y[4] != min(z[4] for z in G[y[0]])])


if __name__ == "__main__":
    {"calis": calis, "rapor": rapor}.get(sys.argv[1] if len(sys.argv) > 1 else "rapor", rapor)()
