"""07.12 kullanıcı: Betfair Exchange PARA AKIŞI (moneyway) — Arbworld'ün herkese açık sayfaları (robots.txt: sayfalar serbest, /api/ yasak -> API'ye dokunulmaz).
Sayfadaki <script id="table-snapshot"> JSON'u okunur: her Betfair pazarı için oranlar (coef_*_new) ve seçenek başına eşleşen para (volume_*).
Fikir: bir seçeneğe giden PARA PAYI, oranın verdiği İHTİMALDEN çok fazlaysa "para girişi" sinyali (maç öncesi + canlı).
Sonuç 7M programından (biten maç, isim + saat eşleşmesi). Sadece okur/kaydeder, bahis yok.
  python3 arb_para.py tara     tek okuma, en büyük para/ihtimal farkları ekrana
  python3 arb_para.py calis    sürekli (TUR_SN), data/arb_para.db
  python3 arb_para.py rapor    sinyallerin karnesi (Betfair oranıyla, %5 komisyon)"""
import json
import os
import re
import sqlite3
import sys
import time
import traceback
import urllib.request
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(KOK, "data", "arb_para.db")
TR = timezone(timedelta(hours=3))
SAYFALAR = {"1x2": "https://arbworld.net/moneyway/football/1x2",
            "au15": "https://arbworld.net/moneyway/football/over-under-1-5",
            "au25": "https://arbworld.net/moneyway/football/over-under-2-5",
            "au35": "https://arbworld.net/moneyway/football/over-under-3-5"}
CIZGI = {"au15": 1.5, "au25": 2.5, "au35": 3.5}
PAZAR_AD = {"1x2": "1X2", "au15": "Alt/Üst 1.5", "au25": "Alt/Üst 2.5", "au35": "Alt/Üst 3.5"}
GIRIS_MIN = 5000.0       # 07.12 kullanıcı: son GIRIS_PEN içinde bir seçeneğe en az 5.000 € YENİ para -> ⚡ para girişi alarmı
GIRIS_PEN = 600          # sn (10 dk)
_OU = {}                 # Alt/Üst sayfalarında coef_1/coef_2 hangisi Üst (1.5 sayfasından otomatik: Üst 1.5 oranı genelde düşük)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
TUR_SN = 180
MIN_HACIM = 1000.0       # pazarda toplam en az 1000 € eşleşmiş para
MIN_FARK = 0.25          # para payı - ihtimal >= 25 puan
KOM = 0.05
SON = os.path.join(KOK, "data", "arb_son.json")        # SAHA 'ARB' sekmesi: son okumanın bütün pazarları


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS snap (mid INTEGER, pazar TEXT, t INTEGER, ko TEXT, lig TEXT, ev TEXT, dep TEXT,
                 oran TEXT, para TEXT, yas INTEGER, PRIMARY KEY (mid, t))""")
    c.execute("""CREATE TABLE IF NOT EXISTS sinyal (mid INTEGER, pazar TEXT, sec TEXT, t INTEGER, ko TEXT, lig TEXT, ev TEXT, dep TEXT,
                 oran REAL, ihtimal REAL, pay REAL, hacim REAL, canli INTEGER, h INTEGER, a INTEGER, PRIMARY KEY (mid, sec))""")
    c.execute("""CREATE TABLE IF NOT EXISTS giris (mid INTEGER, pazar TEXT, sec TEXT, blok INTEGER, t INTEGER, ko TEXT, lig TEXT, ev TEXT, dep TEXT,
                 oran REAL, delta REAL, dk INTEGER, canli INTEGER, hacim REAL, h INTEGER, a INTEGER, PRIMARY KEY (mid, sec, blok))""")
    for tb in ("sinyal", "giris"):                     # 07.12: sinyal anındaki maç dakikası + skor
        for col in ("mdk TEXT", "g1 INTEGER", "g2 INTEGER"):
            try:
                c.execute(f"ALTER TABLE {tb} ADD COLUMN {col}")
            except sqlite3.OperationalError:
                pass
    c.execute("CREATE TABLE IF NOT EXISTS sonuc (mid INTEGER PRIMARY KEY, h INTEGER, a INTEGER)")
    # 09.12 kullanıcı: 🔄 GEL GEL — Alt/Üst'te küçük para (<10.000 €) aşırı yığılınca (para payı − ihtimal ≥ 40 puan, maç öncesi)
    # karşı taraf oynanır + Volkano sanal kupon (kasa 100 €, en az 1 €, üst sınır yok, yarım Kelly)
    c.execute("""CREATE TABLE IF NOT EXISTS gelgel (mid INTEGER, pazar TEXT, sec TEXT, ters TEXT, cz REAL, t INTEGER, ko TEXT, lig TEXT,
                 ev TEXT, dep TEXT, fark REAL, para REAL, ih REAL, bf REAL, vk REAL, vk_t INTEGER, p REAL, tutar REAL, durum TEXT,
                 getiri REAL, h INTEGER, a INTEGER, PRIMARY KEY (mid, sec))""")
    # 09.12 kullanıcı "izleyelim": 🔄 SÜRPRİZ ADAYI — 1X2'de büyük para (10.000 €+) maça 6 saatten fazla kala yığıldı ama oran
    # ilk okumadan kapanışa YÜKSELDİ (piyasa parayı kabul etmiyor) -> yığılan taraf kazanamaz (karşı çifte şans). Sadece kayıt + karne.
    c.execute("""CREATE TABLE IF NOT EXISTS surpriz (mid INTEGER PRIMARY KEY, ko TEXT, lig TEXT, ev TEXT, dep TEXT, sec TEXT, para REAL,
                 fark REAL, ilk REAL, son REAL, saat REAL, ih REAL, h INTEGER, a INTEGER)""")
    try:
        c.execute("ALTER TABLE gelgel ADD COLUMN kelly REAL")
    except sqlite3.OperationalError:
        pass   # 07.12: kapanış karnesi için her pazarın sonucu
    c.execute("CREATE INDEX IF NOT EXISTS snap_mt ON snap(mid, t)")
    c.execute("DELETE FROM snap WHERE t < ?", (int(time.time()) - 3 * 86400,))
    return c


def oku(pazar):
    req = urllib.request.Request(SAYFALAR[pazar], headers=UA)
    with urllib.request.urlopen(req, timeout=30) as f:
        s = f.read().decode("utf-8", "replace")
    m = re.search(r'<script[^>]*id="table-snapshot"[^>]*>(.*?)</script>', s, re.S)
    if not m:
        return [], None
    d = json.loads(m.group(1))
    out = []
    D = d.get("data") or []
    if pazar.startswith("au") and "ust" not in _OU and pazar == "au15" and D:
        az = sum(1 for r in D if (r.get("coef_1_new") or 0) and (r.get("coef_2_new") or 0) and r["coef_1_new"] < r["coef_2_new"])
        _OU["ust"] = "1" if az > len(D) / 2 else "2"
    for r in D:
        secs = [k[len("volume_"):] for k in r if k.startswith("volume_")]
        O = {k: r.get(f"coef_{k}_new") or r.get(f"coef_{k}") for k in secs}
        if pazar.startswith("au"):                       # Alt/Üst: 'x' yok; 1/2 -> Üst/Alt
            secs = [k for k in secs if k != "x" and O.get(k)]
        V = {k: float(r.get(f"volume_{k}") or 0) for k in secs}
        O = {k: O[k] for k in secs}
        if not secs or not all(O.values()):
            continue
        if pazar.startswith("au"):
            u = _OU.get("ust", "2")
            ad = {u: "Üst", ("1" if u == "2" else "2"): "Alt"}
            O = {ad.get(k, k): v for k, v in O.items()}
            V = {ad.get(k, k): v for k, v in V.items()}
        out.append({"mid": r.get("market_id"), "pazar": pazar, "ko": r.get("date"), "lig": r.get("leage") or r.get("league") or "",
                    "ev": r.get("home") or "", "dep": r.get("away") or "", "oran": {k: round(float(v), 3) for k, v in O.items()}, "para": V,
                    "son": r.get("last_update")})
    return out, d.get("data_age_seconds")


def analiz(m):
    """seçenek başına: ihtimal (marjsız), para payı, fark"""
    O, V = m["oran"], m["para"]
    top = sum(V.values())
    t = sum(1 / v for v in O.values())
    R = []
    for k in O:
        p = (1 / O[k]) / t
        pay = V[k] / top if top else 0
        R.append({"sec": k, "oran": O[k], "ihtimal": p, "pay": pay, "fark": pay - p})
    return top, R


def _ko(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except Exception:
        return None


_M7 = {"t": 0, "P": {}, "A": {}}      # 7M canlı program + adlar (skor/dakika için)
_ESL = {}                                # Arbworld (ev, dep, ko) -> 7M id


def _m7_canli():
    """7M canlı program (90 sn önbellek) + takım adları (m7 ad önbelleği)"""
    import m7
    if time.time() - _M7["t"] < 90 and _M7["P"]:
        return _M7
    try:
        P = {i: x for i, x in m7.program().items() if x["durum"] in (1, 2, 3, 4)}
        c7 = m7._db()
        try:
            for i in P:
                if i not in _M7["A"]:
                    try:
                        _M7["A"][i] = m7.ad(i, c7)[:2]
                    except Exception:
                        pass
        finally:
            c7.close()
        _M7.update(t=time.time(), P=P)
    except Exception:
        pass
    return _M7


def _skor(ev, dep, ko):
    """canlı maçın 7M'deki (dakika, ev gol, dep gol, durum) ya da None"""
    import m7
    import pin_xb as X
    k = (ev, dep, ko)
    M = _m7_canli()
    i = _ESL.get(k)
    if i is None:
        kd = _ko(ko); en = None
        for j, (ta, tb) in M["A"].items():
            x = M["P"].get(j)
            if not x or (x.get("ko") and kd and abs((x["ko"] - kd).total_seconds()) > 2 * 3600):
                continue
            s1, s2 = X._benz(ev, ta), X._benz(dep, tb)
            if s1 >= 0.5 and s2 >= 0.5 and s1 + s2 >= 1.3 and (en is None or s1 + s2 > en[0]):
                en = (s1 + s2, j)
        if not en:
            return None
        i = _ESL[k] = en[1]
    x = M["P"].get(i)
    if not x:
        return None
    return {"dk": "Bitti" if x["durum"] == 4 else m7.dakika(x), "g1": x["ev"], "g2": x["dep"], "durum": x["durum"]}


def _karar(pz, sec, g1, g2):
    """Alt/Üst'te skor çizgiyi geçtiyse sonuç belli -> sinyal anlamsız"""
    L = CIZGI.get(pz)
    if L is None or g1 is None:
        return False
    return g1 + g2 > L                                     # Üst kazandı / Alt kaybetti, ikisi de belli


def tara(c=None, yaz=True):
    now = int(time.time())
    adet = 0
    TUM = []
    if "ust" not in _OU:                                   # Alt/Üst eşlemesi önce 1.5 sayfasından
        try:
            oku("au15")
        except Exception:
            pass
    for pz in SAYFALAR:
        try:
            L, yas = oku(pz)
        except Exception as e:
            print(pz, "okunamadı", type(e).__name__, str(e)[:100]); continue
        S = []
        for m in L:
            ko = _ko(m["ko"])
            canli = 1 if ko and ko.timestamp() <= now else 0
            sk = None
            if canli:
                try:
                    sk = _skor(m["ev"], m["dep"], m["ko"])
                except Exception:
                    sk = None
                if sk and sk["durum"] == 4:
                    canli = 2                              # bitti (Arbworld hâlâ listeliyor)
            # canlıda: SADECE maç başladıktan sonra giren para (başlama öncesi son okuma çıkarılır)
            V = m["para"]; mac_ici = False
            if canli and c is not None and ko:
                b0 = c.execute("SELECT para FROM snap WHERE mid=? AND t<=? ORDER BY t DESC LIMIT 1", (m["mid"], int(ko.timestamp()))).fetchone()
                if b0:
                    P0 = json.loads(b0[0])
                    V = {k: max(0.0, v - float(P0.get(k, 0) or 0)) for k, v in m["para"].items()}
                    mac_ici = True
            top, R = analiz(dict(m, para=V))
            g1 = sk["g1"] if sk else None; g2 = sk["g2"] if sk else None; dks = sk["dk"] if sk else None
            GR = []
            if c is not None and canli != 2:               # ⚡ son 10 dk yeni para
                onc = c.execute("SELECT t, para FROM snap WHERE mid=? AND t>=? AND t<? ORDER BY t LIMIT 1", (m["mid"], now - GIRIS_PEN - 60, now)).fetchone()
                if onc:
                    P0 = json.loads(onc[1])
                    for k, v in m["para"].items():
                        dv = v - float(P0.get(k, 0) or 0)
                        if dv >= GIRIS_MIN and not _karar(pz, k, g1, g2):
                            dk_ = max(1, round((now - onc[0]) / 60))
                            GR.append({"sec": k, "delta": round(dv), "dk": dk_, "oran": m["oran"][k]})
                            c.execute("INSERT OR IGNORE INTO giris (mid, pazar, sec, blok, t, ko, lig, ev, dep, oran, delta, dk, canli, hacim, mdk, g1, g2) "
                                      "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                      (m["mid"], pz, k, now // 1800, now, m["ko"], m["lig"], m["ev"], m["dep"], m["oran"][k], round(dv), dk_,
                                       1 if canli else 0, round(sum(m["para"].values())), dks, g1, g2))
            sig = top >= MIN_HACIM and any(z["fark"] >= MIN_FARK and not _karar(pz, z["sec"], g1, g2) for z in R) and canli != 2 \
                and (mac_ici or not canli)
            TUM.append({"mid": m["mid"], "pazar": pz, "ko": m["ko"], "saat": ko.astimezone(TR).strftime("%d.%m %H:%M") if ko else "?",
                        "dk": dks, "g1": g1, "g2": g2, "mac_ici": mac_ici, "lig": m["lig"], "ev": m["ev"], "dep": m["dep"],
                        "top": round(top), "top_hepsi": round(sum(m["para"].values())), "canli": canli, "yas": yas,
                        "R": [{"sec": z["sec"], "oran": z["oran"], "ih": round(100 * z["ihtimal"]), "pay": round(100 * z["pay"]),
                               "fark": round(100 * z["fark"]), "para": round(V[z["sec"]])} for z in R],
                        "sig": sig, "giris": GR, "pad": PAZAR_AD.get(pz, pz), "zaman": datetime.fromtimestamp(now, TR).strftime("%H:%M")})
            if c is not None:
                c.execute("INSERT OR IGNORE INTO snap VALUES (?,?,?,?,?,?,?,?,?,?)", (m["mid"], pz, now, m["ko"], m["lig"], m["ev"], m["dep"],
                          json.dumps(m["oran"]), json.dumps(m["para"]), yas))
            if not sig:
                continue
            for r in R:
                if r["fark"] >= MIN_FARK and not _karar(pz, r["sec"], g1, g2):
                    S.append((r["fark"], m, r, top, canli, dks, g1, g2))
                    if c is not None:
                        c.execute("INSERT OR IGNORE INTO sinyal (mid, pazar, sec, t, ko, lig, ev, dep, oran, ihtimal, pay, hacim, canli, mdk, g1, g2) "
                                  "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (m["mid"], pz, r["sec"], now, m["ko"], m["lig"], m["ev"], m["dep"], r["oran"], round(r["ihtimal"], 4),
                                   round(r["pay"], 4), round(top, 2), 1 if canli else 0, dks, g1, g2))
        S.sort(key=lambda z: -z[0])
        print(f"== {pz}: {len(L)} pazar · veri yaşı {yas} sn · sinyal {len(S)}")
        for fark, m, r, top, canli, dks, g1, g2 in S[:25]:
            ko = _ko(m["ko"])
            ne = f"🔴{dks}' {g1}-{g2}" if canli else "⏳" + (ko.astimezone(TR).strftime('%d.%m %H:%M') if ko else '?')
            print(f"  {ne} {m['ev'][:20]} - {m['dep'][:20]} | {m['lig'][:22]}"
                  f" | {r['sec']} @{r['oran']} · ihtimal %{100 * r['ihtimal']:.0f} · para %{100 * r['pay']:.0f} (+{100 * fark:.0f}) · {top:,.0f}€")
        adet += len(S)
    if c is not None:
        c.commit()
        try:
            json.dump({"t": now, "M": TUM}, open(SON + ".tmp", "w"), ensure_ascii=False)
            os.replace(SON + ".tmp", SON)
        except Exception:
            pass
    return adet


_AD = [(r"\bMan Utd\b", "Manchester United"), (r"\bMan City\b", "Manchester City"), (r"\bUtd\b", "United"),
       (r"\bParis St-G\b", "Paris Saint Germain PSG"), (r"\bSt-G\b", "Saint Germain"), (r"\bNottm\b", "Nottingham"),
       (r"\bSheff\b", "Sheffield"), (r"\bSheffield Wed\b", "Sheffield Wednesday"), (r"\bDag and Red\b", "Dagenham Redbridge"),
       (r"\bWolves\b", "Wolverhampton Wolves"), (r"\bSpurs\b", "Tottenham Spurs"), (r"\bQPR\b", "Queens Park Rangers QPR"),
       (r"\bMunich\b", "Munich Munchen"), (r"\bPrague\b", "Prague Praha"), (r"\bSporting Lisbon\b", "Sporting CP Lisbon"),
       (r"\bMilton K Dons\b", "Milton Keynes Dons MK"), (r"\bMK Dons\b", "Milton Keynes Dons MK"), (r"\bB'mouth\b", "Bournemouth"),
       (r"\bW Brom\b", "West Bromwich"), (r"\bWest Brom\b", "West Bromwich Albion"), (r"\bCrystal Pal\b", "Crystal Palace"),
       (r"\bAth Bilbao\b", "Athletic Bilbao"), (r"\bAtl Madrid\b", "Atletico Madrid"), (r"\bInter\b", "Inter Internazionale"),
       (r"\bGladbach\b", "Monchengladbach Gladbach"), (r"\bLeverkusen\b", "Bayer Leverkusen"), (r"\bPSV\b", "PSV Eindhoven"),
       (r"\bVan BB\b", "Van BB Vanspor"), (r"\bEl Geish\b", "El Geish Gaish Talaea"), (r"\bKaragumruk\b", "Fatih Karagumruk")]


def _arb_ad(x):
    """09.12: Arbworld kısaltmaları (Man Utd, Paris St-G ...) -> NowGoal'da eşleşecek uzun ad"""
    for k, v in _AD:
        x = re.sub(k, v, x)
    return x


def _ng_genel(ev, dep, bas):
    """09.12: adı sadece genel kelimeden oluşan takım (Rangers, Sporting ...) ng_sonuc'ta hiç eşleşmez ->
    o tarafın bütün kelimeleri NowGoal adında olmalı, diğer tarafta özgün ortak kelime; U19/U21 ayrı, ±2 saat, tek aday"""
    try:
        import iddaa_ani as IA
        import nowgoal as ng
        e, d, ek = IA._norm(ev), IA._norm(dep), IA._ek2(ev) | IA._ek2(dep)
        if not (e and d) or not (not (e - IA.GENEL) or not (d - IA.GENEL)):
            return None
        n = sqlite3.connect(f"file:{ng.DB_FILE}?mode=ro", uri=True, timeout=20)
        R = n.execute("SELECT home, away, kickoff_utc, ft_h, ft_a FROM ng_match WHERE status='finished' AND ft_h IS NOT NULL "
                      "AND kickoff_utc BETWEEN ? AND ?", (datetime.fromtimestamp(bas - 3 * 3600, timezone.utc).strftime("%Y-%m-%d"),
                                                          datetime.fromtimestamp(bas + 3 * 3600, timezone.utc).strftime("%Y-%m-%dT23:59"))).fetchall()
        n.close()
        aday = []
        for h_, a_, ko, fh, fa in R:
            try:
                kt = datetime.fromisoformat(str(ko).replace(" ", "T").replace("Z", "+00:00"))
                kt = kt if kt.tzinfo else kt.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if abs(kt.timestamp() - bas) > 2 * 3600 or IA._ek2(h_) | IA._ek2(a_) != ek:
                continue
            hn, an = IA._norm(h_), IA._norm(a_)
            ok_e = e <= hn if not (e - IA.GENEL) else bool((e & hn) - IA.GENEL)     # Rangers ⊆ Glasgow Rangers
            ok_d = d <= an if not (d - IA.GENEL) else bool((d & an) - IA.GENEL)
            if ok_e and ok_d:
                aday.append((fh, fa))
        return aday[0] if len(aday) == 1 else None
    except Exception:
        return None


def gecis_t(c, mid, sec, esik=10000):
    """09.12: yığılan taraftaki para esik'i İLK ne zaman geçti (snap zamanı) — yoksa None"""
    for t, pj in c.execute("SELECT t, para FROM snap WHERE mid=? ORDER BY t", (mid,)):
        V = json.loads(pj)
        k = sec if sec in V else next((x for x in V if x.lower() == str(sec).lower()), None)
        if k is not None and float(V.get(k) or 0) >= esik:
            return t
    return None


SON_SAAT = 3600   # 09.12 kullanıcı onayı: 💰 sadece para 10.000 €'yu maça ≤ 1 saat kala geçtiyse (test: 9 sinyal %89, ROI +59; erken para %57–60)


def sonuclandir(c):
    """başlamasının üzerinden 2.5 saat geçmiş sinyaller: 7M programında biten maç (isim + ±3 saat)"""
    import m7
    import pin_xb as X
    now = datetime.now(timezone.utc)
    bek = c.execute("SELECT DISTINCT mid, ko, ev, dep FROM sinyal WHERE h IS NULL UNION SELECT DISTINCT mid, ko, ev, dep FROM giris WHERE h IS NULL "
                    "UNION SELECT DISTINCT s.mid, s.ko, s.ev, s.dep FROM snap s LEFT JOIN sonuc o ON o.mid = s.mid WHERE o.mid IS NULL").fetchall()
    bek = [b for b in bek if _ko(b[1]) and timedelta(minutes=100) < now - _ko(b[1]) < timedelta(hours=72)]   # 09.12: 30 sa -> 72 sa (snap 3 gün)
    if not bek:
        return
    P = {i: x for i, x in m7.program().items() if x["durum"] == 4}
    c7 = m7._db()
    try:
        A = {}
        for i, x in P.items():
            try:
                A[i] = (m7.ad(i, c7), x)
            except Exception:
                pass
    finally:
        c7.close()
    for mid, ko, ev, dep in bek:
        k = _ko(ko); en = None
        for i, ((ta, tb, mn), x) in A.items():
            if x.get("ko") and abs((x["ko"] - k).total_seconds()) > 3 * 3600:
                continue
            s1, s2 = X._benz(ev, ta), X._benz(dep, tb)
            if s1 >= 0.5 and s2 >= 0.5 and s1 + s2 >= 1.3 and (en is None or s1 + s2 > en[0]):
                en = (s1 + s2, x)
        h = a = None
        if en:
            h, a = en[1]["ev"], en[1]["dep"]
        elif now - k > timedelta(hours=2, minutes=30):
            # 09.12 kullanıcı: CL maçları (Man Utd, Paris St-G, Roma ...) 7M'de ad tutmadığı için hiç sonuçlanmıyordu ->
            # yedek: NowGoal bitmiş maçlar (iddaa_sinyal.ng_sonuc sıkı eşleştirme: ortak özgün kelime, U19/U21 ayrı, ±2 saat, tek aday)
            try:
                import iddaa_sinyal as IS
                r = IS.ng_sonuc(f"{_arb_ad(ev)} - {_arb_ad(dep)}", k.timestamp()) or _ng_genel(_arb_ad(ev), _arb_ad(dep), k.timestamp())
                if r:
                    h, a = r
            except Exception:
                pass
        if h is not None:
            c.execute("UPDATE sinyal SET h=?, a=? WHERE mid=?", (h, a, mid))
            c.execute("UPDATE giris SET h=?, a=? WHERE mid=?", (h, a, mid))
            c.execute("INSERT OR REPLACE INTO sonuc VALUES (?,?,?)", (mid, h, a))
    c.commit()


def kazandi(pz, sec, h, a):
    s_ = str(sec).lower()
    if pz == "1x2":
        return {"1": h > a, "x": h == a, "2": h < a}.get(s_)
    L = CIZGI.get(pz)
    if L is None:
        return None
    if s_ in ("üst", "over"):
        return h + a > L
    if s_ in ("alt", "under"):
        return h + a < L
    return None


def rapor():
    c = db()
    R = c.execute("SELECT pazar, sec, oran, ihtimal, pay, hacim, canli, h, a, ev, dep, ko FROM sinyal").fetchall()
    B = [r for r in R if r[7] is not None and kazandi(r[0], r[1], r[7], r[8]) is not None]
    print(f"sinyal {len(R)} · sonuçlanan {len(B)}")
    for ad, f in (("HEPSİ", lambda r: True), ("maç öncesi", lambda r: not r[6]), ("canlı", lambda r: r[6]),
                  ("fark 40+ puan", lambda r: r[4] - r[3] >= 0.40), ("hacim 10.000€+", lambda r: r[5] >= 10000),
                  ("oran < 2.5", lambda r: r[2] < 2.5), ("oran 2.5+", lambda r: r[2] >= 2.5)):
        X = [r for r in B if f(r)]
        if not X:
            continue
        w = sum(1 for r in X if kazandi(r[0], r[1], r[7], r[8]))
        net = sum((1 + (r[2] - 1) * (1 - KOM) - 1) if kazandi(r[0], r[1], r[7], r[8]) else -1 for r in X)
        print(f"  {ad:<16} {len(X):>4} · tuttu %{round(100 * w / len(X))} (oranın ihtimali %{round(100 * sum(r[3] for r in X) / len(X))})"
              f" · Betfair oranıyla ROI {100 * net / len(X):+.1f}")


def sayfa():
    """SAHA 'ARB' sekmesi: canlı / maç öncesi kartlar (en büyük para-ihtimal farkı önce) + bitenler + karne"""
    out = {"C": [], "O": [], "B": [], "karne": [], "yas": None}
    try:
        d = json.load(open(SON))
        out["yas"] = int(time.time() - d.get("t", 0))
        M = sorted(d.get("M") or [], key=lambda m: (not m.get("giris"), not m["sig"], -max((z["fark"] for z in m["R"]), default=0)))
        now_ = time.time()
        out["C"] = [m for m in M if not m["canli"] and _ko(m["ko"]) and _ko(m["ko"]).timestamp() - now_ <= 3600]   # ⏱ başlamasına ≤ 60 dk
        out["O"] = [m for m in M if not m["canli"] and (m["top"] >= MIN_HACIM or m.get("giris"))]
    except Exception:
        pass
    if os.path.exists(DB):
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        try:
            R = c.execute("SELECT pazar, sec, oran, ihtimal, pay, hacim, canli, h, a, ev, dep, ko, lig, t, mdk, g1, g2, mid FROM sinyal ORDER BY t DESC").fetchall()
        finally:
            c.close()
        B = [r for r in R if r[7] is not None and kazandi(r[0], r[1], r[7], r[8]) is not None]
        for r in B[:150]:
            ko = _ko(r[11])
            out["B"].append({"sec": r[1], "oran": r[2], "ih": round(100 * r[3]), "pay": round(100 * r[4]), "top": round(r[5]), "canli": r[6],
                             "son": f"{r[7]}-{r[8]}", "mac": f"{r[9]} - {r[10]}", "lig": r[12], "saat": ko.astimezone(TR).strftime("%d.%m %H:%M") if ko else "?",
                             "ok": kazandi(r[0], r[1], r[7], r[8]), "t": r[13], "pad": PAZAR_AD.get(r[0], r[0]),
                             "an": datetime.fromtimestamp(r[13], TR).strftime("%d.%m %H:%M"), "mdk": r[14], "sk": f"{r[15]}-{r[16]}" if r[15] is not None else None})
        for ad, f in (("Hepsi", lambda r: True), ("Maç öncesi", lambda r: not r[6]), ("Canlı", lambda r: r[6]),
                      ("Fark 40+ puan", lambda r: r[4] - r[3] >= 0.40), ("Hacim 10.000€+", lambda r: r[5] >= 10000)):
            X = [r for r in B if f(r)]
            if not X:
                continue
            w = sum(1 for r in X if kazandi(r[0], r[1], r[7], r[8]))
            net = sum(((r[2] - 1) * (1 - KOM)) if kazandi(r[0], r[1], r[7], r[8]) else -1 for r in X)
            out["karne"].append({"ad": ad, "n": len(X), "w": w, "yuz": round(100 * w / len(X)), "bek": round(100 * sum(r[3] for r in X) / len(X)),
                                 "net": round(net, 2), "roi": round(100 * net / len(X), 1)})
        out["bekleyen"] = len(R) - len(B)
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        try:
            G = c.execute("SELECT pazar, sec, oran, delta, dk, canli, h, a, ev, dep, ko, lig, t, hacim, mdk, g1, g2, mid FROM giris ORDER BY t DESC").fetchall()
        except sqlite3.OperationalError:
            G = []
        finally:
            c.close()
        GB = [g for g in G if g[6] is not None and kazandi(g[0], g[1], g[6], g[7]) is not None]
        for g in GB[:100]:
            out["B"].append({"sec": g[1], "oran": g[2], "ih": None, "pay": None, "top": round(g[13] or 0), "canli": g[5], "son": f"{g[6]}-{g[7]}",
                             "mac": f"{g[8]} - {g[9]}", "lig": g[11], "saat": datetime.fromtimestamp(g[12], TR).strftime("%d.%m %H:%M"),
                             "ok": kazandi(g[0], g[1], g[6], g[7]), "delta": round(g[3]), "dk": g[4], "pad": PAZAR_AD.get(g[0], g[0]), "t": g[12],
                             "an": datetime.fromtimestamp(g[12], TR).strftime("%d.%m %H:%M"), "mdk": g[14], "sk": f"{g[15]}-{g[16]}" if g[15] is not None else None})
        out["B"].sort(key=lambda b: -(b.get("t") or 0))
        for ad, f in (("⚡ Para girişi (5.000€+/10 dk)", lambda g: True), ("⚡ canlıda", lambda g: g[5]), ("⚡ 20.000€+", lambda g: g[3] >= 20000)):
            X = [g for g in GB if f(g)]
            if not X:
                continue
            w = sum(1 for g in X if kazandi(g[0], g[1], g[6], g[7]))
            net = sum(((g[2] - 1) * (1 - KOM)) if kazandi(g[0], g[1], g[6], g[7]) else -1 for g in X)
            out["karne"].append({"ad": ad, "n": len(X), "w": w, "yuz": round(100 * w / len(X)), "bek": round(100 * sum(1 / g[2] for g in X) / len(X)),
                                 "net": round(net, 2), "roi": round(100 * net / len(X), 1)})
        out["bekleyen"] += len(G) - len(GB)
        # 💰 KAPANIŞ: maç listeden düşmeden önceki son okuma (başlama anı) — para yığılan taraf ne yaptı
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        try:
            K = c.execute("""SELECT s.pazar, s.oran, s.para, o.h, o.a, s.mid, s.ko FROM sonuc o JOIN snap s ON s.mid = o.mid
                             WHERE s.t = (SELECT MAX(t) FROM snap x WHERE x.mid = o.mid AND x.t <= CAST(strftime('%s', s.ko) AS INTEGER) + 120)""").fetchall()
        except sqlite3.OperationalError:
            K = []
        finally:
            c.close()
        KS = []
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        for pz, oj, pj, h, a, kmid, kko in K:
            O, V = json.loads(oj), json.loads(pj)
            top, RR = analiz({"oran": O, "para": V})
            if top < MIN_HACIM:
                continue
            for z in RR:
                if z["fark"] >= MIN_FARK and kazandi(pz, z["sec"], h, a) is not None:
                    son_saat = False
                    if top * z["pay"] >= 10000:
                        gt, kk = gecis_t(c, kmid, z["sec"]), _ko(kko)
                        son_saat = bool(gt and kk and gt >= kk.timestamp() - SON_SAAT)
                    KS.append((z["oran"], z["ihtimal"], kazandi(pz, z["sec"], h, a), top, z["fark"], son_saat))
        c.close()
        for ad, f in (("💰 Kapanış yığılması (+25)", lambda k: True), ("💰 Kapanış +40 puan", lambda k: k[4] >= 0.40),
                      ("💰 Kapanış 10.000€+", lambda k: k[3] >= 10000),
                      ("💰 10.000€+ SON SAAT (oynanan)", lambda k: k[5])):
            X_ = [k for k in KS if f(k)]
            if not X_:
                continue
            w = sum(1 for k in X_ if k[2])
            net = sum(((k[0] - 1) * (1 - KOM)) if k[2] else -1 for k in X_)
            out["karne"].append({"ad": ad, "n": len(X_), "w": w, "yuz": round(100 * w / len(X_)), "bek": round(100 * sum(k[1] for k in X_) / len(X_)),
                                 "net": round(net, 2), "roi": round(100 * net / len(X_), 1)})
        # 09.12: 🔄 sürpriz adayı (izleme) — yığılan taraf KAZANAMAZ; oran = karşı çifte şans ≈ 1/(1−ihtimal) × 0.95
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        try:
            SZ = c.execute("SELECT sec, ih, h, a FROM surpriz WHERE h IS NOT NULL").fetchall()
        except sqlite3.OperationalError:
            SZ = []
        finally:
            c.close()
        if SZ:
            okl = [((h > a) if s_ == "1" else (a > h)) is False for s_, ih, h, a in SZ]
            net = sum((0.95 / max(1 - ih, .02) - 1) if ok else -1 for ok, (s_, ih, h, a) in zip(okl, SZ))
            out["karne"].append({"ad": "🔄 Sürpriz adayı (izleme · karşı çifte şans)", "n": len(SZ), "w": sum(okl),
                                 "yuz": round(100 * sum(okl) / len(SZ)), "bek": round(100 * sum(1 - z[1] for z in SZ) / len(SZ)),
                                 "net": round(net, 2), "roi": round(100 * net / len(SZ), 1)})
        # 07.12 kullanıcı: sinyaller kaybolmasın — sonuç bekleyen bütün kayıtlı sinyal + alarmlar
        now = time.time()
        for r in R:
            if r[7] is not None:
                continue
            ko = _ko(r[11])
            if ko and ko.timestamp() < now - 4 * 3600:
                continue
            out.setdefault("A", []).append({"tur": "💶", "pazar": r[0], "pad": PAZAR_AD.get(r[0], r[0]), "sec": r[1], "oran": r[2],
                                             "ne": f"para %{round(100 * r[4])} / ihtimal %{round(100 * r[3])}", "top": round(r[5]), "canli": r[6],
                                             "mac": f"{r[9]} - {r[10]}", "lig": r[12], "ko": ko.astimezone(TR).strftime("%d.%m %H:%M") if ko else "?",
                                             "an": datetime.fromtimestamp(r[13], TR).strftime("%d.%m %H:%M"), "mdk": r[14],
                                             "sk": f"{r[15]}-{r[16]}" if r[15] is not None else None, "t": r[13],
                                             "pay": round(100 * r[4]), "ih": round(100 * r[3]), "mid": r[17]})
        for g in G:
            if g[6] is not None:
                continue
            ko = _ko(g[10])
            if ko and ko.timestamp() < now - 4 * 3600:
                continue
            out.setdefault("A", []).append({"tur": "⚡", "pazar": g[0], "pad": PAZAR_AD.get(g[0], g[0]), "sec": g[1], "oran": g[2],
                                             "ne": f"{g[4]} dk'da +{round(g[3]):,} €".replace(",", "."), "top": round(g[13] or 0), "canli": g[5],
                                             "mac": f"{g[8]} - {g[9]}", "lig": g[11], "ko": ko.astimezone(TR).strftime("%d.%m %H:%M") if ko else "?",
                                             "an": datetime.fromtimestamp(g[12], TR).strftime("%d.%m %H:%M"), "mdk": g[14],
                                             "sk": f"{g[15]}-{g[16]}" if g[15] is not None else None, "t": g[12],
                                             "delta": round(g[3]), "mid": g[17]})
        out["A"] = sorted(out.get("A") or [], key=lambda a_: -a_["t"])
        for a_ in out["A"]:
            try:
                kt = datetime.strptime(a_["ko"], "%d.%m %H:%M").replace(year=datetime.now(TR).year, tzinfo=TR).timestamp()
            except Exception:
                kt = 0
            a_["yakin"] = kt - now <= 3600
        # 08.12 kullanıcı "profesyonel kart": maç başına tek kart, her bahis bir kez ("ne oyna" açık), ⚡ girişler toplanır
        GA = {}
        for a_ in sorted(out["A"], key=lambda x: x["t"]):
            try:
                kt_ = datetime.strptime(a_["ko"], "%d.%m %H:%M").replace(year=datetime.now(TR).year, tzinfo=TR).timestamp()
            except Exception:
                kt_ = 0
            g = GA.setdefault(a_["mac"], {"mac": a_["mac"], "lig": a_["lig"], "ko": a_["ko"], "yakin": a_["yakin"], "B": {}, "t": 0,
                                          "basladi": kt_ <= now, "kalan": max(0, int((kt_ - now) // 60)), "kt": kt_})
            g["t"] = max(g["t"], a_["t"])
            L = CIZGI.get(a_["pazar"])
            sl = str(a_["sec"]).lower()
            if L is None:
                ne = {"1": "Ev sahibi kazanır (1)", "x": "Beraberlik (X)", "2": "Deplasman kazanır (2)"}.get(sl, a_["sec"])
            else:
                n = int(L + 0.5)
                ne = f"{L:g} Üst ({n}+ gol)" if sl in ("üst", "over") else f"{L:g} Alt (en çok {n - 1} gol)"
            k = (a_["pazar"], sl)
            b_ = g["B"].get(k)
            if not b_:
                b_ = g["B"][k] = {"ne": ne, "oran": a_["oran"], "ilk": a_["an"][-5:], "canli": a_["canli"], "mdk": a_["mdk"], "sk": a_["sk"],
                                  "giris": 0, "n": 0, "yig": None, "son_oran": a_["oran"], "mid": a_.get("mid"), "sec": a_["sec"], "t_giris": None}
            b_["son_oran"] = a_["oran"]
            if a_["tur"] == "⚡":
                b_["n"] += 1
                if b_["t_giris"] is None:
                    b_["t_giris"] = a_["t"]
            else:
                b_["yig"] = True
        # 08.12 düzeltme: rakamlar SON okumadan, tek kaynaktan (çakışan 10 dk pencereleri toplanınca yeni para toplamı aşıyordu)
        #   bu tarafta = son okumada bu seçenekteki para, toplam = pazarın son toplamı,
        #   yeni para = son okuma - ilk ⚡ alarmından ÖNCEKİ okuma (her zaman <= bu tarafta <= toplam)
        if GA and os.path.exists(DB):
            c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
            try:
                for g in GA.values():
                    for b_ in g["B"].values():
                        son = c.execute("SELECT para, oran FROM snap WHERE mid=? ORDER BY t DESC LIMIT 1", (b_["mid"],)).fetchone()
                        if not son:
                            continue
                        V, O = json.loads(son[0]), json.loads(son[1])
                        sec = b_["sec"] if b_["sec"] in V else next((k for k in V if k.lower() == str(b_["sec"]).lower()), None)
                        if sec is None:
                            continue
                        top = sum(V.values()); burada = V[sec]
                        b_["gecis"] = gecis_t(c, b_["mid"], sec)
                        b_["son_oran"] = O.get(sec, b_["son_oran"])
                        t_ = sum(1 / v for v in O.values() if v)
                        b_["durum"] = {"burada": round(burada), "top": round(top), "pay": round(100 * burada / top) if top else 0,
                                       "ih": round(100 * (1 / O[sec]) / t_) if O.get(sec) and t_ else 0}
                        if b_["t_giris"]:
                            b0 = c.execute("SELECT para FROM snap WHERE mid=? AND t>=? AND t<? ORDER BY t LIMIT 1",
                                           (b_["mid"], b_["t_giris"] - GIRIS_PEN - 60, b_["t_giris"])).fetchone()
                            if b0:
                                b_["giris"] = max(0, round(burada - float(json.loads(b0[0]).get(sec, 0) or 0)))
            finally:
                c.close()
        out["GA"] = []
        for g in sorted(GA.values(), key=lambda g: -g["t"]):
            # 09.12 kullanıcı: sadece kârlı gruplar gösterilir — ⚡ para girişi (5.000 €+/10 dk; karne %70, ROI +13) ve
            # maça 1 saatten az kala / başlamışken o tarafta 10.000 €+ (💰 kapanış 10.000 €+ karnesi %83, ROI +52). Diğerleri (yığılma, fark 40+) gizli.
            iyi = []
            for b_ in g["B"].values():
                para = (b_.get("durum") or {}).get("burada") or 0
                # 09.12 kullanıcı: %35 altı kâr eden hiçbir şey istemiyor -> ⚡ para girişi (ROI +13) de kaldırıldı, sadece 💰 10.000 €+ (ROI +52)
                erken = bool(g.get("kt") and b_.get("gecis") and b_["gecis"] < g["kt"] - SON_SAAT)
                if para >= 10000 and (g["yakin"] or g["basladi"]) and not erken:
                    b_["etiket"] = "💰 10.000 €+ SON SAAT"
                else:
                    continue
                iyi.append(b_)
            if not iyi:
                continue
            g["B"] = sorted(iyi, key=lambda b_: -(b_["giris"] or 0))
            out["GA"].append(g)
    return out


GG_FARK, GG_PARA = 0.40, 10000.0
GG_KASA0, GG_MIN, GG_P0, GG_AG = 100.0, 1.0, 0.80, 15     # p ön bilgisi: test %80 (15 sinyal), sonuçlarla güncellenir
GG_VERGI = 0.12                                          # Volkano vergisi yalnız TOPLAM kârdan düşülür (Kelly'ye karışmaz)


def gg_kasa(c):
    net = c.execute("SELECT COALESCE(SUM(getiri - tutar), 0) FROM gelgel WHERE durum IN ('kazandı', 'kaybetti')").fetchone()[0]
    acik = c.execute("SELECT COALESCE(SUM(tutar), 0) FROM gelgel WHERE durum='açık'").fetchone()[0]
    return round(GG_KASA0 + net, 2), round(acik, 2)


def gg_p(c):
    w, n = c.execute("SELECT COALESCE(SUM(CASE WHEN (ters='Alt' AND h + a < cz) OR (ters='Üst' AND h + a > cz) THEN 1 ELSE 0 END), 0), "
                     "COUNT(*) FROM gelgel WHERE h IS NOT NULL").fetchone()
    return (w + GG_P0 * GG_AG) / (n + GG_AG)


def gg_vk(ev, dep, ko, ters, cz):
    """Volkano maç öncesi Toplam Gol (pazar 18) ters tarafın oranı"""
    try:
        import joe
        pz = joe._vk_pazarlar(_arb_ad(ev), _arb_ad(dep), ko.timestamp()) or {}
        o = ((pz.get("18") or {}).get(str(float(cz))) or {}).get("OVER" if ters == "Üst" else "UNDER")
        return float(o) if o else None
    except Exception:
        return None


def gg_dengele(c):
    """09.12 kullanıcı: tutar TOPLAM kasaya göre yarım Kelly (sıra avantajı yok); açık kuponların toplamı kasayı aşarsa
    hepsi aynı oranda küçültülür; en az 1 €, üst sınır yok. Yeni kupon açıldıkça bütün açık kuponlar yeniden dağıtılır."""
    kasa = gg_kasa(c)[0]
    A_ = c.execute("SELECT mid, sec, vk, p, kelly FROM gelgel WHERE durum='açık'").fetchall()
    if not A_:
        return {}
    ist = {}
    for mid, sec, vk, p, f in A_:
        if f is None:
            f = (p * vk - 1) / (vk - 1) if vk and vk > 1 and p else 0
        ist[(mid, sec)] = max(GG_MIN, kasa * max(f, 0) / 2)
    top = sum(ist.values())
    k = min(1.0, kasa / top) if top > 0 else 1.0
    T = {key: round(max(GG_MIN, v * k), 2) for key, v in ist.items()}
    for (mid, sec), t in T.items():
        c.execute("UPDATE gelgel SET tutar=? WHERE mid=? AND sec=?", (t, mid, sec))
    return T


def gelgel_tur(c):
    """yeni GEL GEL sinyallerini kaydet, Volkano oranını bul, kupon aç; bitenleri sonuçlandır"""
    now = time.time()
    for mid, pz, sec, t, ko, lig, ev, dep, ih, pay, hac in c.execute(
            "SELECT mid, pazar, sec, t, ko, lig, ev, dep, ihtimal, pay, hacim FROM sinyal WHERE canli=0 AND pazar!='1x2' "
            "AND pay - ihtimal >= ? AND hacim * pay < ? AND NOT EXISTS (SELECT 1 FROM gelgel g WHERE g.mid=sinyal.mid AND g.sec=sinyal.sec)",
            (GG_FARK, GG_PARA)).fetchall():
        ters = "Alt" if str(sec).lower() in ("üst", "over") else "Üst"
        sn = c.execute("SELECT oran FROM snap WHERE mid=? ORDER BY t DESC LIMIT 1", (mid,)).fetchone()
        bf = (json.loads(sn[0]) or {}).get(ters) if sn else None
        k = _ko(ko)
        durum = "bekliyor" if k and k.timestamp() > now else "geçmiş"      # eski kayıt: sadece karne
        c.execute("INSERT OR IGNORE INTO gelgel (mid, pazar, sec, ters, cz, t, ko, lig, ev, dep, fark, para, ih, bf, durum, tutar, getiri) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,0)",
                  (mid, pz, sec, ters, CIZGI[pz], t, ko, lig, ev, dep, round(pay - ih, 4), round(hac * pay), ih, bf or round(1 / max(1 - ih, .02), 2), durum))
        print(f"🔄 GEL GEL {ev} - {dep} · {PAZAR_AD.get(pz)} {sec} yığıldı (+{100 * (pay - ih):.0f}p, {hac * pay:,.0f} €) → OYNA {ters} {CIZGI[pz]:g}", flush=True)
    # Volkano oranı: başlamadan önce, 10 dk'da bir dene; bulununca o anki oranla kupon
    for mid, sec, ters, cz, ko, ev, dep in c.execute(
            "SELECT mid, sec, ters, cz, ko, ev, dep FROM gelgel WHERE durum='bekliyor' AND COALESCE(vk_t, 0) < ?", (now - 600,)).fetchall():
        k = _ko(ko)
        if not k or k.timestamp() <= now:
            c.execute("UPDATE gelgel SET durum='oran yok' WHERE mid=? AND sec=?", (mid, sec)); continue
        o = gg_vk(ev, dep, k, ters, cz)
        c.execute("UPDATE gelgel SET vk_t=? WHERE mid=? AND sec=?", (int(now), mid, sec))
        if not o:
            continue
        p = gg_p(c)
        f = (p * o - 1) / (o - 1) if o > 1 else -1
        durum = "açık" if f > 0 else "değer yok"
        c.execute("UPDATE gelgel SET vk=?, p=?, kelly=?, tutar=0, durum=? WHERE mid=? AND sec=?", (o, round(p, 3), round(f, 4), durum, mid, sec))
        tutar = gg_dengele(c).get((mid, sec), 0)
        print(f"🎫 GEL GEL kupon {ev} - {dep} · {ters} {cz:g} @{o} · p {p:.2f} · Kelly {f:.2f} · {durum} {tutar} € · kasa {gg_kasa(c)[0]} €", flush=True)
    # sonuç
    for mid, sec, ters, cz, tutar, vk, durum, h, a in c.execute(
            "SELECT g.mid, g.sec, g.ters, g.cz, g.tutar, g.vk, g.durum, o.h, o.a FROM gelgel g JOIN sonuc o ON o.mid=g.mid WHERE g.h IS NULL").fetchall():
        kaz = (h + a < cz) if ters == "Alt" else (h + a > cz)
        if durum == "açık":
            durum, getiri = ("kazandı", round(tutar * vk, 2)) if kaz else ("kaybetti", 0)
        else:
            getiri = 0
        c.execute("UPDATE gelgel SET h=?, a=?, durum=?, getiri=? WHERE mid=? AND sec=?", (h, a, durum, getiri, mid, sec))
    c.commit()


def gelgel_sayfa():
    if not os.path.exists(DB):
        return {}
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
    try:
        kol = ("mid", "pazar", "sec", "ters", "cz", "t", "ko", "lig", "ev", "dep", "fark", "para", "ih", "bf", "vk", "p", "tutar", "durum", "getiri", "h", "a")
        L = [dict(zip(kol, r)) for r in c.execute(f"SELECT {', '.join(kol)} FROM gelgel ORDER BY ko DESC")]
        kasa, acik = gg_kasa(c)
        p = gg_p(c)
    except sqlite3.OperationalError:
        return {}
    finally:
        c.close()
    now = time.time()
    for x in L:
        k = _ko(x["ko"])
        x["saat"] = k.astimezone(TR).strftime("%d.%m %H:%M") if k else "?"
        x["an"] = datetime.fromtimestamp(x["t"], TR).strftime("%d.%m %H:%M")
        x["basladi"] = bool(k and k.timestamp() <= now)
        x["kalan"] = round((k.timestamp() - now) / 60) if k and not x["basladi"] else None
        x["pad"] = PAZAR_AD.get(x["pazar"], x["pazar"])
        x["tuttu"] = None if x["h"] is None else ((x["h"] + x["a"] < x["cz"]) if x["ters"] == "Alt" else (x["h"] + x["a"] > x["cz"]))
    B = [x for x in L if x["tuttu"] is not None]
    w = sum(1 for x in B if x["tuttu"])
    roi = round(100 * sum((x["bf"] * 0.95 - 1) if x["tuttu"] else -1 for x in B) / len(B), 1) if B else None
    K = [x for x in L if x["durum"] in ("kazandı", "kaybetti")]
    yat = sum(x["tutar"] for x in K)
    net = round(kasa - GG_KASA0, 2)
    return {"acik": [x for x in L if not x["basladi"]], "bekleyen": [x for x in L if x["basladi"] and x["tuttu"] is None],
            "biten": B[:60], "karne": {"n": len(B), "w": w, "roi": roi},
            "kupon": {"kasa": kasa, "acik": acik, "net": net, "net_v": round(net * (1 - GG_VERGI), 2) if net > 0 else net, "p": round(100 * p),
                      "n": len(K), "w": sum(1 for x in K if x["durum"] == "kazandı"),
                      "roi": round(100 * sum(x["getiri"] - x["tutar"] for x in K) / yat, 1) if yat else None,
                      "L": [x for x in L if x["vk"] or x["durum"] in ("değer yok", "kasa yok", "oran yok")][:60]}}


SURPRIZ_SAAT = 6


def surpriz_tur(c):
    """başlamış (ama 72 saatten eski olmayan) 1X2 maçlarında kapanış okumasına bak; şartı tutanı kaydet, sonucu bağla"""
    now = time.time()
    for mid, ko, lig, ev, dep in c.execute("SELECT DISTINCT s.mid, s.ko, s.lig, s.ev, s.dep FROM snap s WHERE s.pazar='1x2' "
                                           "AND NOT EXISTS (SELECT 1 FROM surpriz z WHERE z.mid=s.mid)").fetchall():
        k = _ko(ko)
        if not k or not (k.timestamp() + 300 < now < k.timestamp() + 72 * 3600):
            continue
        S = c.execute("SELECT t, oran, para FROM snap WHERE mid=? AND t <= ? ORDER BY t", (mid, k.timestamp() + 120)).fetchall()
        if len(S) < 2:
            continue
        O, V = json.loads(S[-1][1]), json.loads(S[-1][2])
        top, R = analiz({"oran": O, "para": V})
        z = max(R, key=lambda z: z["fark"])
        sec = str(z["sec"]).lower()
        if sec not in ("1", "2") or z["fark"] < MIN_FARK or top * z["pay"] < 10000:
            continue
        ilk = json.loads(S[0][1]).get(z["sec"])
        gt = gecis_t(c, mid, z["sec"])
        if not ilk or not gt or gt >= k.timestamp() - SURPRIZ_SAAT * 3600 or z["oran"] <= ilk:
            continue
        c.execute("INSERT OR IGNORE INTO surpriz (mid, ko, lig, ev, dep, sec, para, fark, ilk, son, saat, ih) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                  (mid, ko, lig, ev, dep, sec, round(top * z["pay"]), round(z["fark"], 3), ilk, z["oran"],
                   round((k.timestamp() - gt) / 3600, 1), round(z["ihtimal"], 4)))
        print(f"🔄 SÜRPRİZ ADAYI {ev} - {dep} · para {sec} ({top * z['pay']:,.0f} €, {(k.timestamp() - gt) / 3600:.0f} sa önce) "
              f"oran {ilk}→{z['oran']} · izleme: {'X2' if sec == '1' else '1X'}", flush=True)
    for mid, in c.execute("SELECT mid FROM surpriz WHERE h IS NULL").fetchall():
        r = c.execute("SELECT h, a FROM sonuc WHERE mid=?", (mid,)).fetchone()
        if r:
            c.execute("UPDATE surpriz SET h=?, a=? WHERE mid=?", (r[0], r[1], mid))
    c.commit()


def calis():
    c = db()
    while True:
        t0 = time.time()
        try:
            n = tara(c)
            sonuclandir(c)
            try:
                gelgel_tur(c)
            except Exception:
                traceback.print_exc()
            try:
                surpriz_tur(c)
            except Exception:
                traceback.print_exc()
            try:
                import garanti                   # 09.12: 🛡 garanti kombine (sanal, Volkano)
                garanti.tur(c)
            except Exception:
                traceback.print_exc()
            try:
                import arb_ek                    # 09.12: İY/MS + doğru skor para akışı kaydı
                arb_ek.tur(c)
            except Exception:
                traceback.print_exc()
            try:
                import p90                       # 09.12: Pattern90 uyarı kaydı (5 dk'da bir)
                p90.tur(c)
            except Exception as e:
                print("Pattern90 hata", type(e).__name__, str(e)[:100], flush=True)
            try:
                import btf_kayit                 # 09.12: BTFOdds Betfair 1X2 para akışı — maç öncesi + CANLI
                btf_kayit.tur(c)
            except Exception as e:
                print("BTFOdds hata", type(e).__name__, str(e)[:100], flush=True)
            try:
                import fp_kayit                  # 09.12: ForzaPitch model ihtimalleri (saatte bir)
                fp_kayit.tur(c)
            except Exception as e:
                print("ForzaPitch hata", type(e).__name__, str(e)[:100], flush=True)
            try:
                import sr_kayit                  # 09.12: soccer-rating günlük tahmin kaydı (saatte bir)
                sr_kayit.tur(c)
            except Exception as e:
                print("soccer-rating hata", type(e).__name__, str(e)[:100], flush=True)
            print(f"{datetime.now(TR):%H:%M:%S} tur bitti · sinyal {n}", flush=True)
        except Exception:
            traceback.print_exc()
        time.sleep(max(30, TUR_SN - (time.time() - t0)))


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "tara"
    {"tara": lambda: tara(None), "calis": calis, "rapor": rapor}[k]()
