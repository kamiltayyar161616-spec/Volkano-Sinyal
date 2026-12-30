"""25.12 kullanıcı: iddaa maç önü 'oynanma yüzdeleri' (% düğmesi) — erken büyük bahisler doğru yeri gösterir mi? SADECE KAYIT.
Kaynak: sportsbookv2.iddaa.com/sportsbook/outcome-play-percentages?sportType=1  ->  {maç: {pazar: {seçenek no: %}}}
        + maç önü bülten (oranlar) /sportsbook/events?st=1&type=0  (aynı maç/pazar numaraları)
Kayıt: maç ilk görüldüğünde BÜTÜN pazarlar (yüzde + oran); sonra MS / Alt-Üst / %10+ oynanan pazarlar:
        bültene girdikten sonraki ilk 1 sa: DAKİKADA BİR · sonra başlamaya 3 sa+ : 60 dk'da bir · 3-1 sa : 20 dk · son 1 sa : 10 dk. Sonuçlar data/iddaa_skor.db'den (analizde).
  python3 iddaa_yuzde.py tara   tek tur · calis   sürekli · ozet   kaç maç/kayıt"""
import json
import os
import sqlite3
import sys
import time
import traceback
import urllib.request

KOK = os.path.dirname(os.path.abspath(__file__))
# 25.12: aynı kayıt basketbol için de — 'basket' argümanı: python3 iddaa_yuzde.py calis basket
SPOR = "basket" if "basket" in sys.argv[2:] else "futbol"
SPT = {"futbol": 1, "basket": 2}[SPOR]                 # iddaa sportType / sid / bülten st
DB = os.path.join(KOK, "data", "iddaa_yuzde.db" if SPOR == "futbol" else "iddaa_yuzde_basket.db")
B = "https://sportsbookv2.iddaa.com/sportsbook/"
TUR_SN = 60             # 25.12: her dakika bülten + yüzde (yeni maçlar ilk 1 saat dakikada bir kaydedilir)
YENI_SN = 3600
POP_ST = {1, 101} if SPOR == "futbol" else {2, 114, 619, 620}   # basket: 2 = maç sonucu (1/2), 114 toplam, 619/620 takım            # her kayıtta tutulan pazar türleri (MS, Alt/Üst) — ayrıca %10+ oynanan her pazar


def _get(yol):
    r = urllib.request.Request(B + yol, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(r, timeout=30) as f:
        return json.loads(f.read().decode("utf-8"))


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS mac (iid INTEGER PRIMARY KEY, ev TEXT, dep TEXT, ci INTEGER, ko INTEGER, ilk_t INTEGER, bri INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS snap (iid INTEGER, t INTEGER, ilk INTEGER, ep REAL, js TEXT, PRIMARY KEY (iid, t))")
    return c


SON, ILK = {}, {}
MSO = {}      # YAMA42: maçın son görülen maç sonucu oranları


def tur(c=None):
    now = int(time.time())
    P = (_get(f"outcome-play-percentages?sportType={SPT}") or {}).get("data") or {}
    try:
        EP = (_get(f"played-event-percentage?sportType={SPT}") or {}).get("data") or {}
    except Exception:
        EP = {}
    E = (_get(f"events?st={SPT}&type=0&version=0") or {}).get("data", {}).get("events", [])
    n_yaz = n_ilk = 0
    for e in E:
        if e.get("sid") != SPT:
            continue
        iid = e["i"]; ko = int(float(e.get("d") or 0) / (1000 if float(e.get("d") or 0) > 1e12 else 1))
        if not ko or ko <= now:          # 25.12: 48 sa sınırı kaldırıldı — maç bültene GERÇEKTEN girdiği an kaydedilir
            continue
        yp = P.get(str(iid)) or {}
        if not yp:
            continue
        son = SON.get(iid)
        if son is None and c is not None:
            r = c.execute("SELECT MAX(t) FROM snap WHERE iid=?", (iid,)).fetchone()
            son = SON[iid] = r[0] if r and r[0] else 0
            r = c.execute("SELECT ilk_t FROM mac WHERE iid=?", (iid,)).fetchone()
            if r:
                ILK[iid] = r[0]
        kalan = ko - now
        ara = 3600 if kalan > 3 * 3600 else 1200 if kalan > 3600 else 600
        if now - ILK.get(iid, now) < YENI_SN:          # bültene yeni giren maç: ilk 1 saat dakikada bir
            ara = 60
        ilk = not son
        ms = tuple(o.get("odd") for m in e.get("m", []) if m.get("st") == (1 if SPOR == "futbol" else 2) for o in m.get("o", []))
        degisti = bool(ms) and iid in MSO and MSO[iid] != ms          # YAMA42: oran değiştiği dakika kaydet
        if ms:
            MSO[iid] = ms
        zamani = ilk or now - son >= ara - 30
        if not zamani and not degisti:
            continue
        js = {}
        for m in e.get("m", []):
            mp = yp.get(str(m.get("i"))) or {}
            if not mp:
                continue
            if not ilk and m.get("st") not in POP_ST and max(mp.values()) < 10:
                continue
            js[str(m["i"])] = [m.get("st"), m.get("sov"), {str(o.get("no")): [o.get("n"), o.get("odd"), mp.get(str(o.get("no")))] for o in m.get("o", [])}]
        if not js:
            continue
        ep = EP.get(str(iid)) if isinstance(EP, dict) else None
        if isinstance(ep, dict):
            ep = next((v for v in ep.values() if isinstance(v, (int, float))), None)
        if c is not None:
            if ilk:
                c.execute("INSERT OR IGNORE INTO mac VALUES (?,?,?,?,?,?,?)", (iid, e.get("hn"), e.get("an"), e.get("ci"), ko, now, e.get("bri")))
                n_ilk += 1
                ILK[iid] = now
            c.execute("INSERT OR REPLACE INTO snap VALUES (?,?,?,?,?)", (iid, now, int(ilk), ep if isinstance(ep, (int, float)) else None, json.dumps(js, separators=(",", ":"))))
        if zamani:          # YAMA42: değişim kaydı eski tempoyu kaydırmasın
            SON[iid] = now
        n_yaz += 1
    if c is not None:
        c.commit()
    print(f"{time.strftime('%d.%m %H:%M')} · {SPOR} · bülten {len(E)} · yüzdesi olan {len(P)} · kayıt {n_yaz} (yeni maç {n_ilk})", flush=True)


def sonuc_cek(c):
    """25.12: biten maçların İY/MS skoru — Volkano sonuç servisi (Betradar birebir). Ham periyotlar da saklanır."""
    c.execute("CREATE TABLE IF NOT EXISTS sonuc (iid INTEGER PRIMARY KEY, iy_ev INTEGER, iy_dep INTEGER, ev INTEGER, dep INTEGER, ham TEXT, t INTEGER)")
    now = int(time.time())
    L = c.execute("""SELECT m.iid, m.bri FROM mac m LEFT JOIN sonuc s ON s.iid=m.iid WHERE m.bri IS NOT NULL AND m.ko < ? AND m.ko > ?
                     AND (s.iid IS NULL OR (s.ev IS NULL AND s.t < ?)) LIMIT 40""", (now - (6900 if SPOR == "futbol" else 8100), now - 4 * 86400, now - 900)).fetchall()
    for iid, bri in L:
        try:
            r = urllib.request.Request(f"https://sportfeedresultsapi.xtreme.bet/api/public/Results/Sport/sr:match:{bri}", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(r, timeout=15) as f:
                P = (json.loads(f.read().decode("utf-8")) or {}).get("periods") or []
        except Exception:
            P = []
        def bul(tipler, adlar):
            for x in P:
                if x.get("type") in tipler or str(x.get("typeName", "")).lower().replace(" ", "") in adlar:
                    try:
                        return int(x["homeScore"]), int(x["awayScore"])
                    except (KeyError, TypeError, ValueError):
                        pass
            return None
        ms = bul((100,), ("fulltime", "regulartime", "ended"))
        iy = bul((1,), ("period1", "1sthalf", "firsthalf", "halftime"))   # futbolda İY = type 1 'Period1' (25.12 doğrulandı)
        if SPOR == "basket":                                              # basket: İY = 1. + 2. çeyrek
            p1, p2 = bul((1,), ("period1",)), bul((2,), ("period2",))
            iy = (p1[0] + p2[0], p1[1] + p2[1]) if p1 and p2 else None
        c.execute("INSERT OR REPLACE INTO sonuc VALUES (?,?,?,?,?,?,?)", (iid, iy[0] if iy else None, iy[1] if iy else None, ms[0] if ms else None, ms[1] if ms else None,
                                                                         json.dumps([(x.get("type"), x.get("typeName"), x.get("homeScore"), x.get("awayScore")) for x in P])[:600], now))
    c.commit()
    return len(L)


def ozet():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("maç", c.execute("SELECT COUNT(*) FROM mac").fetchone()[0], "· kayıt", c.execute("SELECT COUNT(*) FROM snap").fetchone()[0],
          "· boyut", round(os.path.getsize(DB) / 1e6, 1), "MB")
    try:
        print("sonuç: denenen", c.execute("SELECT COUNT(*) FROM sonuc").fetchone()[0], "· skorlu", c.execute("SELECT COUNT(*) FROM sonuc WHERE ev IS NOT NULL").fetchone()[0],
              "· örnek ham", c.execute("SELECT ham FROM sonuc ORDER BY t DESC LIMIT 1").fetchone())
    except Exception:
        pass
    for iid, js in c.execute("SELECT iid, js FROM snap ORDER BY t DESC LIMIT 1"):
        print("örnek", iid, js[:400])


def calis():
    c = db()
    while True:
        t0 = time.time()
        try:
            tur(c)
        except Exception:
            traceback.print_exc()
        if int(time.time()) % 900 < TUR_SN:              # 15 dk'da bir sonuç
            try:
                sonuc_cek(c)
            except Exception:
                traceback.print_exc()
        time.sleep(max(30, TUR_SN - (time.time() - t0)))


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "tara"
    {"tara": lambda: tur(None), "calis": calis, "ozet": ozet, "sonuc": lambda: print("sonuç çekilen", sonuc_cek(db()))}[k]()
