"""09.12 kullanıcı: 3+ SİNYAL — GOLDEN ÖNCE NE OLUYOR? (ucuz_bot'a dokunmaz, ayrı servis: baski)
3+ sinyali (Ucuz A/Ü: aynı maç + skor + aynı dakikada 3+ ucuz Üst) gelen her maçı sinyalden itibaren 1 DAKİKADA BİR izler:
  iddaa canlı takip istatistiği (Betgenius teamStats, olaydaki bgi): tehlikeli atak, atak, isabetli şut, toplam şut, korner,
  topla oynama, kart  +  iddaa skor / dakika / kırmızı kart.
  09.12: + 1xBet canlı istatistiği (service-api/LiveFeed GetGameZip SC.ST; robots izinli): xG, atak, tehlikeli atak, şut, korner, top, kart
  -> her okumada ayrıca xev/xdep sütunlarına; iddaa istatistiği yoksa ev/dep de 1xBet'ten (kaynak '1xbet'), en son LiveScore.
Maç bitene (ya da sinyalden 120 dk sonrasına) kadar kayıt. Gol olan ve olmayan sinyaller karşılaştırılır:
  golden önceki 5/10 dk'da dakika başına tehlikeli atak / şut / korner, sinyalden gole kadar kaç tehlikeli atak, baskı yapan taraf golü atıyor mu.
  servis : python3 baski.py           (systemd: baski)
  analiz : python3 baski.py analiz"""
import json
import os
import sqlite3
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone

import requests

import istat_ajan as IS

KOK = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(KOK, "data", "baski.db")
UDB = os.path.join(KOK, "data", "ucuz_bot.db")
TR = timezone(timedelta(hours=3))
ARALIK = 60
IZLE_DK = 120
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
_b = [None]
_uyari = {}


def bot():
    """iddaa canlı olay listesi (bgi için) — ucuz_bot ile aynı kaynak: /root/iddaa-bot/m7_bot"""
    if _b[0] is None:
        sys.path.insert(0, "/root/iddaa-bot")
        cwd = os.getcwd()
        import m7_bot
        os.chdir(cwd)
        _b[0] = m7_bot
    return _b[0]


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS sinyal (iid INTEGER, g1 INTEGER, g2 INTEGER, ts INTEGER, dk REAL, mac TEXT, lig TEXT, n INTEGER,
                 bgi INTEGER, fh INTEGER, fa INTEGER, PRIMARY KEY (iid, g1, g2))""")
    c.execute("""CREATE TABLE IF NOT EXISTS snap (iid INTEGER, t INTEGER, dk REAL, g1 INTEGER, g2 INTEGER, rc INTEGER, ev TEXT, dep TEXT,
                 PRIMARY KEY (iid, t))""")
    for tb, col in (("snap", "kaynak TEXT"), ("snap", "xev TEXT"), ("snap", "xdep TEXT"), ("sinyal", "xb INTEGER")):
        try:
            c.execute(f"ALTER TABLE {tb} ADD COLUMN {col}")
        except sqlite3.OperationalError:
            pass
    return c


# ----------------------------------------------------------------- 1xBet canlı istatistik
XB_ST = {"Attacks": "atak", "Dangerous attacks": "tatak", "Possession %": "top", "Shots on target": "isabetli",
         "Shots off target": "isabetsiz", "Corner": "korner", "Yellow cards": "sari", "Red card": "kirmizi", "xG": "xg"}


def xb_liste():
    import pin_xb as P
    V = P._xb("/Get1x2_VZip?sports=1&count=500&lng=en&mode=4&country=1&getEmpty=true").get("Value") or []
    return [g for g in V if g.get("O1") and g.get("O2") and not any(k in (g.get("L") or "") for k in
            ("Cyber", "eSports", "Esports", "Short Football", "FIFA", "Statistics", "Alternative", "Specials"))]


def xb_esle(mac, L):
    import pin_xb as P
    try:
        ev, dep = [x.strip() for x in (mac or "").split(" - ", 1)]
    except ValueError:
        return None
    best = None
    for g in L:
        if P._ek(ev) | P._ek(dep) != P._ek(g["O1"]) | P._ek(g["O2"]):
            continue
        a, b = P._benz(ev, g["O1"]), P._benz(dep, g["O2"])
        if a >= 0.6 and b >= 0.6 and (not best or a + b > best[0]):
            best = (a + b, g["I"])
    return best[1] if best else None


def xb_istat(gid):
    """1xBet maç detayı -> {"ev": {...}, "dep": {...}} (sut = isabetli + isabetsiz)"""
    import pin_xb as P
    d = P._xb(f"/GetGameZip?id={gid}&lng=en&isSubGames=true&GroupEvents=true&countevents=50&grMode=2").get("Value") or {}
    ST = (d.get("SC") or {}).get("ST") or []
    R = next((x.get("Value") for x in ST if x.get("Key") == 0), None) or []
    ev, dep = {}, {}
    for r in R:
        k = XB_ST.get(r.get("N"))
        if not k:
            continue
        f = float if k == "xg" else int
        try:
            ev[k], dep[k] = f(r.get("S1") or 0), f(r.get("S2") or 0)
        except ValueError:
            continue
    if not ev:
        return None
    for t in (ev, dep):
        t["sut"] = t.get("isabetli", 0) + t.get("isabetsiz", 0)
    return {"ev": ev, "dep": dep}


def yeni_sinyaller(c):
    """ucuz_bot.db iz: aynı (iid, skor) ve aynı dakika diliminde 3+ Üst -> 3+ sinyali"""
    if not os.path.exists(UDB):
        return
    u = sqlite3.connect(f"file:{UDB}?mode=ro", uri=True, timeout=20)
    now = int(time.time())
    R = u.execute("""SELECT iid, g1, g2, t / 60 AS an, MIN(t), MIN(dk), MAX(mac), MAX(lig), COUNT(*) FROM iz
                     WHERE t > ? AND sinyal LIKE 'Üst%' GROUP BY iid, g1, g2, an HAVING COUNT(*) >= 3""", (now - IZLE_DK * 60,)).fetchall()
    u.close()
    for iid, g1, g2, _, ts, dk, mac, lig, n in R:
        if c.execute("INSERT OR IGNORE INTO sinyal (iid, g1, g2, ts, dk, mac, lig, n) VALUES (?,?,?,?,?,?,?,?)",
                     (iid, g1, g2, ts, dk, mac, lig, n)).rowcount:
            print(f"🎯 3+ izleniyor: {mac} · {g1}-{g2} · {int(dk)}' · {n} sinyal", flush=True)
    c.commit()


def tur(c):
    yeni_sinyaller(c)
    now = int(time.time())
    T = {r[0]: r for r in c.execute("SELECT iid, MAX(ts), MAX(bgi) FROM sinyal WHERE ts > ? GROUP BY iid", (now - IZLE_DK * 60,))}
    if not T:
        return 0
    try:
        b = bot()
        L = b.s.get(b.EVENTS, timeout=15).json().get("data", {}).get("events", [])
        BG = {e.get("i"): e.get("bgi") for e in L if e.get("bgi")}
    except Exception as e:
        BG = {}
        if not _uyari.get("liste"):
            print("iddaa olay listesi okunamadı:", type(e).__name__, str(e)[:120], flush=True); _uyari["liste"] = 1
    MAC = {r[0]: r[1] for r in c.execute("SELECT iid, MAX(mac) FROM sinyal GROUP BY iid")}
    XB = {r[0]: r[1] for r in c.execute("SELECT iid, MAX(xb) FROM sinyal GROUP BY iid")}
    XL = None
    n = 0
    for iid, ts, bgi in T.values():
        bgi = bgi or BG.get(iid)
        if bgi:
            c.execute("UPDATE sinyal SET bgi=? WHERE iid=? AND bgi IS NULL", (bgi, iid))
        try:
            d = S.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{iid}", timeout=10).json().get("data") or {}
            sc = d.get("sc") or {}
            g1, g2 = int((sc.get("ht") or {}).get("c") or 0), int((sc.get("at") or {}).get("c") or 0)
            dk = float(str(sc.get("min") or 0).replace("+", "").split(":")[0] or 0)
            rc = int((sc.get("ht") or {}).get("rc") or 0) + int((sc.get("at") or {}).get("rc") or 0)
        except Exception:
            continue
        if not sc:                                          # maç bitti / listeden düştü
            continue
        if not bgi:
            bgi = d.get("bgi") or (d.get("e") or {}).get("bgi") if isinstance(d, dict) else None
            if bgi:
                c.execute("UPDATE sinyal SET bgi=? WHERE iid=?", (bgi, iid))
        xst = None                                          # 09.12: 1xBet istatistiği (xG + tehlikeli atak) her okumada
        try:
            if not XB.get(iid):
                XL = XL if XL is not None else xb_liste()
                XB[iid] = xb_esle(MAC.get(iid), XL)
                if XB[iid]:
                    c.execute("UPDATE sinyal SET xb=? WHERE iid=?", (XB[iid], iid))
            if XB.get(iid):
                xst = xb_istat(XB[iid])
        except Exception as e:
            if not _uyari.get(("xb", iid)):
                print(f"1xBet okunamadı: {MAC.get(iid)} · {type(e).__name__} {str(e)[:100]}", flush=True); _uyari[("xb", iid)] = 1
        st, kay = None, None
        if bgi:
            try:
                st = IS.idd_istat(bgi, zorla=True); kay = "iddaa" if st else None
            except Exception:
                st = None
        if not st and xst:                                  # 09.12: iddaa yoksa 1xBet
            st, kay = xst, "1xbet"
        if not st:                                          # yedek: LiveScore (tehlikeli atak YOK; şut, isabet, korner, top, kart var)
            try:
                ev_, dep_ = [x.strip() for x in (MAC.get(iid) or "").split(" - ", 1)]
                m = IS.esle(ev_, dep_)
                if m:
                    st = IS.istat(m["eid"], zorla=True); kay = "livescore" if st else None
            except Exception:
                st = None
        if not st and not _uyari.get(iid):
            print(f"istatistik yok: {MAC.get(iid)} · bgi={bgi} · 1xBet/LiveScore eşleşmedi", flush=True); _uyari[iid] = 1
        c.execute("INSERT OR IGNORE INTO snap (iid, t, dk, g1, g2, rc, ev, dep, kaynak, xev, xdep) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (iid, now, dk, g1, g2, rc, json.dumps((st or {}).get("ev")), json.dumps((st or {}).get("dep")), kay,
                   json.dumps((xst or {}).get("ev")), json.dumps((xst or {}).get("dep"))))
        n += 1
    # son skor (maç bittiyse iddaa sonuç; yoksa son okuma) — analiz zaten snap'ten okur
    c.commit()
    return n


def calis():
    c = db()
    print(f"baski servisi başladı · {ARALIK} sn", flush=True)
    while True:
        t0 = time.time()
        try:
            n = tur(c)
            if n:
                print(f"{datetime.now(TR):%H:%M:%S} {n} maç okundu", flush=True)
        except Exception:
            traceback.print_exc()
        time.sleep(max(5, ARALIK - (time.time() - t0)))


# ----------------------------------------------------------------- ANALİZ
def analiz():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=20)
    SG = c.execute("SELECT iid, g1, g2, ts, dk, mac FROM sinyal ORDER BY ts").fetchall()
    SN = {}
    for r in c.execute("SELECT iid, t, dk, g1, g2, rc, ev, dep, xev, xdep FROM snap ORDER BY t"):
        SN.setdefault(r[0], []).append(r)
    c.close()

    def deg(x, k):
        try:
            return (json.loads(x[6]) or {}).get(k, 0) + (json.loads(x[7]) or {}).get(k, 0)
        except (TypeError, ValueError):
            return None

    def xg(x):
        try:
            a, b = json.loads(x[8] or "null"), json.loads(x[9] or "null")
            return (a["xg"] + b["xg"]) if a and b and "xg" in a else None
        except (TypeError, ValueError, KeyError, IndexError):
            return None

    def xg_dk(a, b, dk_):
        return None if xg(a) is None or xg(b) is None else (xg(b) - xg(a)) / dk_

    def yan(x, k):
        try:
            return (json.loads(x[6]) or {}).get(k, 0), (json.loads(x[7]) or {}).get(k, 0)
        except (TypeError, ValueError):
            return None, None

    GOL, YOK = [], []
    for iid, g1, g2, ts, dk0, mac in SG:
        L = [x for x in SN.get(iid, []) if x[1] >= ts - 90 and x[3] + x[4] >= g1 + g2]
        L = [x for x in L if x[6] and x[6] != "null" and json.loads(x[6])]
        if len(L) < 3:
            continue
        i_gol = next((i for i, x in enumerate(L) if x[3] + x[4] > g1 + g2), None)
        bas = L[0]
        if i_gol is not None:
            g = L[i_gol]; once = L[:i_gol]
            if not once:
                continue
            son = once[-1]
            dk_s = max(1.0, son[2] - bas[2])
            atan = "ev" if g[3] > g1 else "dep"
            # golden önceki son 5 dk penceresi (eldeki okumalarla)
            pen = [x for x in once if x[2] >= son[2] - 5] or [son]
            p0 = pen[0]; pdk = max(1.0, son[2] - p0[2])
            te, td = yan(son, "tatak"); te0, td0 = yan(bas, "tatak")
            GOL.append({"mac": mac, "sure": g[2] - dk0, "dk": dk0, "tatak_dk": (deg(son, "tatak") - deg(bas, "tatak")) / dk_s,
                        "son5_tatak_dk": (deg(son, "tatak") - deg(p0, "tatak")) / pdk, "sut_dk": (deg(son, "sut") - deg(bas, "sut")) / dk_s,
                        "isabet": deg(son, "isabetli") - deg(bas, "isabetli"), "korner": deg(son, "korner") - deg(bas, "korner"),
                        "tatak_top": deg(son, "tatak") - deg(bas, "tatak"),
                        "baski": "ev" if (te - te0) > (td - td0) else "dep", "atan": atan, "xg_dk": xg_dk(bas, son, dk_s)})
        else:
            son = L[-1]
            dk_s = max(1.0, son[2] - bas[2])
            pen = [x for x in L if x[2] >= son[2] - 5] or [son]
            p0 = pen[0]; pdk = max(1.0, son[2] - p0[2])
            YOK.append({"mac": mac, "sure": son[2] - dk0, "dk": dk0, "tatak_dk": (deg(son, "tatak") - deg(bas, "tatak")) / dk_s,
                        "son5_tatak_dk": (deg(son, "tatak") - deg(p0, "tatak")) / pdk, "sut_dk": (deg(son, "sut") - deg(bas, "sut")) / dk_s,
                        "isabet": deg(son, "isabetli") - deg(bas, "isabetli"), "korner": deg(son, "korner") - deg(bas, "korner"),
                        "tatak_top": deg(son, "tatak") - deg(bas, "tatak"), "xg_dk": xg_dk(bas, son, dk_s)})

    def ort(X, k):
        V = [x[k] for x in X if x.get(k) is not None]
        return sum(V) / len(V) if V else 0
    print(f"\n=== 3+ SİNYAL · golden önce ne oluyor · {len(SG)} sinyal · istatistikli: gol olan {len(GOL)} · gol olmayan {len(YOK)} ===")
    if GOL:
        S_ = sorted(x["sure"] for x in GOL)
        print(f"sinyalden gole süre: medyan {S_[len(S_) // 2]:.0f} dk · %25'i {S_[len(S_) // 4]:.0f} dk içinde · %75'i {S_[3 * len(S_) // 4]:.0f} dk içinde")
    print(f"\n{'':34}{'GOL OLAN':>12}{'GOL OLMAYAN':>14}")
    for ad, k in (("tehlikeli atak / dk (sinyal→)", "tatak_dk"), ("son 5 dk tehlikeli atak / dk", "son5_tatak_dk"),
                  ("toplam şut / dk", "sut_dk"), ("isabetli şut (adet)", "isabet"), ("korner (adet)", "korner"),
                  ("tehlikeli atak (adet)", "tatak_top"), ("1xBet xG artışı / dk", "xg_dk"), ("sinyal dakikası", "dk"), ("izlenen süre (dk)", "sure")):
        print(f"  {ad:<32}{ort(GOL, k):>12.2f}{ort(YOK, k):>14.2f}")
    if GOL:
        ok = sum(1 for x in GOL if x["baski"] == x["atan"])
        print(f"\nbaskı yapan taraf (sinyalden sonra daha çok tehlikeli atak) golü attı: {ok}/{len(GOL)} (%{round(100 * ok / len(GOL))})")
        print("\nsinyalden gole kadar tehlikeli atak sayısı (kaç kez olursa gol oluyor):")
        T_ = sorted(x["tatak_top"] for x in GOL)
        for q, ad in ((0.25, "%25"), (0.5, "medyan"), (0.75, "%75")):
            print(f"  {ad:<7} {T_[min(len(T_) - 1, int(q * len(T_)))]:.0f} tehlikeli atak")
    print("\n--- tek tek ---")
    for x in GOL[-15:]:
        print(f"  ⚽ {x['mac'][:34]:<34} {x['dk']:.0f}' → +{x['sure']:.0f} dk · tatak/dk {x['tatak_dk']:.2f} · son5 {x['son5_tatak_dk']:.2f} · "
              f"isabet {x['isabet']} · korner {x['korner']} · baskı {x['baski']} / atan {x['atan']}")
    for x in YOK[-10:]:
        print(f"  ∅ {x['mac'][:34]:<34} {x['dk']:.0f}' · {x['sure']:.0f} dk izlendi · tatak/dk {x['tatak_dk']:.2f} · isabet {x['isabet']} · korner {x['korner']}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "analiz":
        analiz()
    else:
        calis()
