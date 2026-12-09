"""İDDAA SİNYAL (08.12 kullanıcı) — iddaa canlıda bir TAKIMIN golüne bakan seçenekleri Pinnacle adilinin yarısından ucuz verirse
("iddaa o takımın golünü biliyor") 1xBet'te o takımın golü oynanır (manuel). Bahis yok, sadece sinyal + kayıt.

Takım yönü (aynı skor):
  ev gol Üst (çizgi > ev golü) · MS 1 (ev önde değilken) · MS X (ev gerideyken) · KG Var (ev 0, dep golü var)  -> EV gol
  aynısı deplasman için                                                                                       -> DEP gol
Ucuz = iddaa oranı × Pinnacle ihtimali ≤ 0.50 (Ucuz A/Ü ile aynı eşik). Aynı skor, aynı yön, 2 dk içindeki farklı ucuz seçenek sayısı = güç.

analiz : test_tum geçmişinden (Pinnacle ihtimali kayıtlı) parametre taraması -> data/iddaa_sinyal_kural.json
         parametre = güç (1 / 2 / 3+) × dakika bandı × takımın durumu (geride / berabere / önde)
         ölçüt  : takım maç sonuna kadar gol atar mı (1xBet "Takım Toplam Gol Üst"), sinyalden sonra ilk 90 sn içinde gelen gol
                  oynanamaz sayılır (örnekten çıkar), fiyat = 1xBet yaklaşık = 0.94 / Pinnacle ihtimali
         ÇALIŞAN = öğrenme (%60, eski) VE sınama (%40, yeni) dönemlerinin İKİSİNDE de kârlı (ROI > 0) ve yeterli örnek.
         Riskli / kârsız parametre hiç sinyal vermez.
calis  : servis döngüsü (20 sn) — test_tum'u canlı okur, sadece ÇALIŞAN parametrede sinyal, data/iddaa_sinyal.json (SAHA /iddaa-sinyal)
Çalıştır: cd /root/Volkano-Sinyal && python3 iddaa_sinyal.py analiz"""
import json
import os
import re
import sqlite3
import sys
import threading
import time
import traceback
from collections import defaultdict
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
TT = "/root/iddaa-bot/test_tum.jsonl"
DB = os.path.join(KOK, "data", "iddaa_sinyal.db")
KURAL = os.path.join(KOK, "data", "iddaa_sinyal_kural.json")
SON = os.path.join(KOK, "data", "iddaa_sinyal.json")
UCUZ_DB = os.path.join(KOK, "data", "ucuz_bot.db")
TR = timezone(timedelta(hours=3))
IDLINK = "https://www.iddaa.com/program/futbol/mac-detay/2/{}/tum-oranlar"

ESIK = 0.50          # ucuz: iddaa oranı × Pinnacle ihtimali
PENCERE = 120        # aynı yöndeki ucuz seçenekler bu kadar sn içinde
OYNANAMAZ = 90       # sinyalden sonra bu kadar sn içinde gelen gol oynanamaz -> örnekten çıkar
MARJ = 0.94          # 1xBet takım gol fiyatı yaklaşık = MARJ / Pinnacle ihtimali
N_OGR, N_SIN = 20, 10
MIN_ROI = 0.15      # 08.12 kullanıcı: iki dönemde de en az +%15, sıfıra yakın (riskli) parametre sinyal vermez
DK_SON = 87
YESIL_SN, SARI_SN = 240, 600
DENEME_GUC = 2       # 08.12 kullanıcı: kanıtlanmamış güç 2 / 3+ sinyaller DENEME olarak görünsün (manuel bakacak)
XB_ANLAR = (0, 30, 60, 120)   # 1xBet oranı sinyalden bu kadar sn sonra kaydedilir (iddaa 1xBet'ten önde mi?)   # ışık: 4 dk'ya kadar OYNA, 10 dk'ya kadar GEÇ, sonra kapandı

DKB = [(0, 30, "0-30'"), (30, 46, "30-45'"), (46, 61, "46-60'"), (61, 76, "61-75'"), (76, 200, "76'+")]


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def dk_bant(dk):
    return next((ad for a, b, ad in DKB if a <= dk < b), "76'+")


def guc(n):
    return "3+" if n >= 3 else str(n)


def durum(yon, g1, g2):
    t, r = (g1, g2) if yon == "EV" else (g2, g1)
    return "geride" if t < r else "berabere" if t == r else "önde"


def yon(st, n, L, g1, g2):
    """ucuz seçenek -> hangi takımın golünü işaret ediyor (EV / DEP / None)"""
    st, n = str(st), str(n)
    if st == "203" and n == "Üst" and L is not None and L > g1:
        return "EV"
    if st == "207" and n == "Üst" and L is not None and L > g2:
        return "DEP"
    if st == "4":
        s = "X" if n in ("0", "X") else n
        if s == "1" and g1 <= g2:
            return "EV"
        if s == "2" and g2 <= g1:
            return "DEP"
        if s == "X" and g1 != g2:
            return "EV" if g1 < g2 else "DEP"
    if st == "131" and n == "Var":
        if g1 == 0 and g2 > 0:
            return "EV"
        if g2 == 0 and g1 > 0:
            return "DEP"
    return None


SEC_AD = {"203": "Ev gol Üst", "207": "Dep gol Üst", "4": "MS", "131": "KG Var"}


def sec_ad(st, n, L):
    st = str(st)
    if st in ("203", "207"):
        return f"{SEC_AD[st]} {L:g}"
    if st == "4":
        return f"MS {'X' if str(n) in ('0', 'X') else n}"
    return SEC_AD.get(st, st)


def kayit(l):
    try:
        x = json.loads(l)
        L = None if x.get("sov") in (None, "None", "") else float(x["sov"])
        if not x.get("odd") or not x.get("p") or float(x["odd"]) <= 1:
            return None
        return {"t": int(x["t"]), "iid": int(x["iid"]), "mid": x.get("mid"), "dk": float(x["dk"]), "g1": int(x["g1"]), "g2": int(x["g2"]),
                "st": str(x["st"]), "L": L, "n": str(x["n"]), "odd": float(x["odd"]), "p": float(x["p"])}
    except (ValueError, KeyError, TypeError):
        return None


def takim_p(R, yon_, g1, g2, t):
    """Pinnacle: takımın en az 1 gol daha atma ihtimali (ev/dep gol Üst g+0.5 kaydı, t'den en çok 180 sn önce, aynı skor)"""
    st, L = ("203", g1 + 0.5) if yon_ == "EV" else ("207", g2 + 0.5)
    best = None
    for x in R:
        if x["st"] == st and x["n"] == "Üst" and x["L"] is not None and abs(x["L"] - L) < 1e-9 and (x["g1"], x["g2"]) == (g1, g2) \
                and t - 180 <= x["t"] <= t + 30:
            if best is None or abs(x["t"] - t) < abs(best["t"] - t):
                best = x
    return best["p"] if best else None


def sinyaller_ham(R):
    return sinyaller(R, celiski=False)


def sinyaller(R, celiski=True):
    """kayıtlar (aynı maç, zamana göre) -> sinyal anları [{yon, g1, g2, t, dk, n, secenekler, p}]"""
    G = {}
    for x in R:
        if x["odd"] * x["p"] > ESIK or not 0.03 <= x["p"] <= 0.97:
            continue
        y = yon(x["st"], x["n"], x["L"], x["g1"], x["g2"])
        if not y:
            continue
        k = (y, x["g1"], x["g2"])
        g = G.setdefault(k, {"t0": x["t"], "S": {}})
        if x["t"] - g["t0"] > PENCERE:
            continue
        sk = (x["st"], x["n"], x["L"])
        if sk not in g["S"]:
            g["S"][sk] = x
    out = []
    for (y, g1, g2), g in G.items():
        o = G.get(("DEP" if y == "EV" else "EV", g1, g2))
        if celiski and o and abs(o["t0"] - g["t0"]) <= PENCERE:       # 08.12: aynı skorda iki takıma birden ucuz -> gürültü, sinyal yok
            continue
        S = sorted(g["S"].values(), key=lambda z: z["t"])
        for i, x in enumerate(S, 1):              # her güç seviyesine ulaşılan an ayrı bir aday (canlıda ilk eşleşen verilir)
            out.append({"yon": y, "g1": g1, "g2": g2, "t": x["t"], "dk": x["dk"], "n": i,
                        "sec": [f"{sec_ad(z['st'], z['n'], z['L'])} @{z['odd']}" for z in S[:i]]})
    return out


def zaman_cizelgesi(iidler):
    """ucuz_bot.db skor tablosu (30 sn hassasiyet): iid -> [(t, g1, g2)]"""
    Z = defaultdict(list)
    if not os.path.exists(UCUZ_DB):
        return Z
    c = sqlite3.connect(f"file:{UCUZ_DB}?mode=ro", uri=True, timeout=30)
    for iid, t, g1, g2 in c.execute("SELECT iid, t, g1, g2 FROM skor ORDER BY t"):
        if iid in iidler:
            Z[iid].append((t, g1, g2))
    c.close()
    return Z


KALICI = 120         # 08.12 kullanıcı (Viking-Feyenoord 3-2 bitti, sistem "gol geldi" dedi): canlı skordaki gol en az 2 dk geri alınmazsa gol


def sonraki_gol(L, t, g1, g2, simdi=None):
    """t'den sonraki ilk GERÇEK gol -> (sn, 'EV'/'DEP') ya da None.
    Hayalet gol (iddaa canlı skoru yazıp KALICI sn içinde geri aldıysa — VAR iptali vb.) sayılmaz.
    simdi verilirse (canlı): KALICI sn dolmamış gol henüz kesin değil -> None"""
    L = sorted(L)
    for i, (tt, a1, a2) in enumerate(L):
        if tt <= t or (a1, a2) == (g1, g2) or a1 + a2 <= g1 + g2:
            continue
        sonra = L[i + 1:]
        if any(x[1] + x[2] < a1 + a2 for x in sonra if x[0] - tt <= KALICI):
            continue                                         # geri alındı: hayalet gol
        if simdi is not None and simdi - tt < KALICI:
            return None                                      # henüz kesinleşmedi
        if a1 > g1:
            return tt - t, "EV"
        if a2 > g2:
            return tt - t, "DEP"
        return None
    return None


# ------------------------------------------------------------------ ANALİZ
def analiz():
    import canli_madenci as CM
    log("test_tum okunuyor")
    M = defaultdict(list)
    for l in open(TT, encoding="utf-8", errors="ignore"):
        x = kayit(l)
        if x:
            M[x["iid"]].append(x)
    K = {}
    for i, R in M.items():
        R.sort(key=lambda z: z["t"])
        K[i] = (next((r["mid"] for r in R if r["mid"]), None), R[0]["t"], max(r["g1"] for r in R), max(r["g2"] for r in R))
    S = CM.sonuclar(K)
    Z = zaman_cizelgesi(set(M))
    log(f"maç {len(M)} · sonucu olan {sum(1 for i in M if S.get(i) and S[i][0] is not None)} · gol zamanı olan {len(Z)}")
    O = []
    for i, R in M.items():
        r = S.get(i)
        if not r or r[0] is None:
            continue
        h, a = r[0], r[1]
        L = Z.get(i) or []
        if not L:                                         # 08.12: sadece gol saati kesin bilinen maçlar (iddaa gecikmesi testi şişirmesin)
            continue
        for s in sinyaller(R):
            if s["dk"] > DK_SON:
                continue
            tg = (h > s["g1"]) if s["yon"] == "EV" else (a > s["g2"])
            sg = sonraki_gol(L, s["t"], s["g1"], s["g2"]) if L else None
            if sg and sg[1] == s["yon"] and sg[0] <= OYNANAMAZ:
                continue                                  # oynanamaz: gol hemen geldi (iddaa geç kaldı)
            p = takim_p(R, s["yon"], s["g1"], s["g2"], s["t"])
            O.append(dict(s, iid=i, w=int(tg), p=p, sg=sg))
    O.sort(key=lambda z: z["t"])
    kes = O[int(len(O) * 0.6)]["t"] if O else 0
    log(f"sinyal adayı {len(O)} (maç {len({o['iid'] for o in O})}) · fiyatı bilinen {sum(1 for o in O if o['p'])}")

    def ozet(L):
        n = len(L)
        w = sum(o["w"] for o in L)
        Lp = [o for o in L if o["p"]]
        roi = sum((MARJ / o["p"] - 1) if o["w"] else -1 for o in Lp) / len(Lp) if Lp else None
        return n, w, roi, (sum(o["p"] for o in Lp) / len(Lp) if Lp else None)

    def zaman(L):
        T = sorted(o["sg"][0] for o in L if o["w"] and o["sg"] and o["sg"][1] == o["yon"])
        if not T:
            return None
        return {"n": len(T), "medyan_dk": round(T[len(T) // 2] / 60, 1), "10dk": round(100 * sum(x <= 600 for x in T) / len(T)),
                "20dk": round(100 * sum(x <= 1200 for x in T) / len(T))}

    A = defaultdict(lambda: ([], []))
    gor = set()
    for o in O:
        d = int(o["t"] >= kes)
        for k in ((guc(o["n"]),), (guc(o["n"]), dk_bant(o["dk"])), (guc(o["n"]), durum(o["yon"], o["g1"], o["g2"])),
                  (guc(o["n"]), dk_bant(o["dk"]), durum(o["yon"], o["g1"], o["g2"]))):
            key = (o["iid"], o["yon"], o["g1"], o["g2"], k)       # her maç-skor-yön bir kez (en düşük güçte ilk an)
            if key in gor:
                continue
            gor.add(key)
            A[k][d].append(o)
    calisan, hepsi = [], []
    for k, (a, b) in A.items():
        if len(a) < 8 or len(b) < 4:
            continue
        za, zb = ozet(a), ozet(b)
        sat = {"k": list(k), "ogr": {"n": za[0], "tut": round(100 * za[1] / za[0]), "roi": None if za[2] is None else round(100 * za[2]),
                                     "pin": None if za[3] is None else round(100 * za[3])},
               "sin": {"n": zb[0], "tut": round(100 * zb[1] / zb[0]), "roi": None if zb[2] is None else round(100 * zb[2]),
                       "pin": None if zb[3] is None else round(100 * zb[3])},
               "zaman": zaman(a + b)}
        n_all = za[0] + zb[0]
        sat["tut"] = round(100 * (za[1] + zb[1]) / n_all)
        sat["min_oran"] = round(1 / max(0.01, (za[1] + zb[1]) / n_all), 2)
        ok = za[0] >= N_OGR and zb[0] >= N_SIN and (za[2] or -1) >= MIN_ROI and (zb[2] or -1) >= MIN_ROI
        sat["ok"] = ok
        sat["guc_puan"] = min(sat["ogr"]["roi"] or 0, sat["sin"]["roi"] or 0)
        hepsi.append(sat)
        if ok:
            calisan.append(sat)
    calisan.sort(key=lambda s: -s["guc_puan"])
    hepsi.sort(key=lambda s: (-len(s["k"]), s["k"]))
    out = {"t": int(time.time()), "n_sinyal": len(O), "n_mac": len({o['iid'] for o in O}), "kes": kes, "calisan": calisan, "hepsi": hepsi,
           "esik": ESIK, "marj": MARJ}
    tmp = KURAL + ".tmp"
    json.dump(out, open(tmp, "w"), ensure_ascii=False)
    os.replace(tmp, KURAL)
    f = lambda z: f"n={z['n']:3d} %{z['tut']:3d} pin%{z['pin'] if z['pin'] is not None else '-':>3} ROI {z['roi'] if z['roi'] is not None else '-':>4}%"
    print(f"\n=== İDDAA SİNYAL · {len(O)} aday sinyal · {out['n_mac']} maç · öğrenme | sınama (1xBet ≈ {MARJ}/Pinnacle) ===")
    for s in hepsi:
        print(f"  {'🟢' if s['ok'] else '⛔'} {' · '.join(s['k']):34s} {f(s['ogr'])} | {f(s['sin'])}"
              + (f" · gol medyan {s['zaman']['medyan_dk']} dk, 10dk %{s['zaman']['10dk']}" if s["zaman"] else ""))
    print(f"ÇALIŞAN parametre: {len(calisan)}")
    return out


# ------------------------------------------------------------------ CANLI
def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS s (key TEXT PRIMARY KEY, t INTEGER, iid INTEGER, mid INTEGER, mac TEXT, lig TEXT, dk REAL,
                 g1 INTEGER, g2 INTEGER, yon TEXT, n INTEGER, sec TEXT, kural TEXT, tut INTEGER, min_oran REAL, pin REAL,
                 zaman TEXT, gol_sn INTEGER, gol_yon TEXT, h INTEGER, a INTEGER, kaz INTEGER)""")
    for k in ("tip TEXT DEFAULT 'ana'", "t_ek INTEGER", "vk_cz REAL", "vk_ust REAL", "vk_t INTEGER"):
        try:
            c.execute(f"ALTER TABLE s ADD COLUMN {k}")
        except sqlite3.OperationalError:
            pass
    c.execute("CREATE TABLE IF NOT EXISTS xb (key TEXT, ofs INTEGER, t INTEGER, js TEXT, PRIMARY KEY (key, ofs))")
    # 09.12 kullanıcı: sanal kupon — her güçlü (0-30') sinyal Volkano oranıyla "maçta 2 gol daha", kasa 100 €, en az 1 €, üst sınır yok, yarım Kelly
    c.execute("""CREATE TABLE IF NOT EXISTS kupon (key TEXT PRIMARY KEY, t INTEGER, mac TEXT, g1 INTEGER, g2 INTEGER, cz REAL, oran REAL,
                 p REAL, tutar REAL, durum TEXT, getiri REAL, h INTEGER, a INTEGER)""")
    return c


_pos = [None]
BUF = defaultdict(list)       # iid -> son 10 dk kayıtları
_ad = {}


def oku():
    if not os.path.exists(TT):
        return 0
    with open(TT, "rb") as f:
        f.seek(0, 2); n = f.tell()
        if _pos[0] is None or _pos[0] > n:
            _pos[0] = max(0, n - 4_000_000)
        f.seek(_pos[0]); b = f.read(); _pos[0] = n
    k = 0
    now = time.time()
    for l in b.decode("utf-8", "ignore").splitlines():
        x = kayit(l)
        if x and now - x["t"] <= 600:
            BUF[x["iid"]].append(x); k += 1
    for i in list(BUF):
        BUF[i] = [x for x in BUF[i] if now - x["t"] <= 600]
        if not BUF[i]:
            del BUF[i]
    return k


def isim(mid):
    if not mid:
        return "?", ""
    mid = int(mid)
    if mid not in _ad:
        try:
            import ucuz_bot as U
            a = U.B().m7_ad(mid)
            _ad[mid] = (f"{a[0]} - {a[1]}", a[2] or "") if a and a[0] else (U.ad(mid), "")
        except Exception:
            _ad[mid] = ("?", "")
    return _ad[mid]


def kural_bul(K, s):
    """sinyale uyan ÇALIŞAN parametrelerden en güçlüsü (yoksa None)"""
    d, b, gg = durum(s["yon"], s["g1"], s["g2"]), dk_bant(s["dk"]), guc(s["n"])
    uy = [k for k in K.get("calisan", []) if all(v in (d, b, gg) for v in k["k"]) and k["k"][0] == gg]
    return max(uy, key=lambda k: (len(k["k"]), k["guc_puan"])) if uy else None


def tur(c, K):
    oku()
    now = int(time.time())
    for iid, R in BUF.items():
        S_ = sinyaller(sorted(R, key=lambda z: z["t"]))
        for y_, g1_, g2_ in {(x["yon"], x["g1"], x["g2"]) for x in sinyaller_ham(sorted(R, key=lambda z: z["t"]))} - \
                {(x["yon"], x["g1"], x["g2"]) for x in S_}:      # 08.12: çelişki sonradan çıktıysa verilen sinyali geri al
            c.execute("DELETE FROM s WHERE key=? AND kaz IS NULL AND gol_yon IS NULL AND t > ?", (f"{iid}|{y_}|{g1_}-{g2_}", now - 600))
        for s in S_:
            if now - s["t"] > 300 or s["dk"] > DK_SON:
                continue
            kr = kural_bul(K, s)
            tip = "ana"
            if not kr:
                if s["n"] < DENEME_GUC:
                    continue
                tip = "deneme"                                   # kanıtlanmamış: sadece kayıt + 1xBet takibi
                kr = {"k": ["DENEME", f"güç {guc(s['n'])}", dk_bant(s["dk"]), durum(s["yon"], s["g1"], s["g2"])], "tut": None, "min_oran": None}
            key = f"{iid}|{s['yon']}|{s['g1']}-{s['g2']}"
            var = c.execute("SELECT n, tip FROM s WHERE key=?", (key,)).fetchone()
            if var:
                if s["n"] > var[0] and now - s["t"] <= 120 and not (var[1] == "ana" and tip == "deneme"):          # aynı sinyal güçlendi (yeni seçenek de ucuzladı)
                    c.execute("UPDATE s SET n=?, sec=?, kural=?, tut=?, min_oran=?, zaman=? WHERE key=? AND kaz IS NULL AND gol_yon IS NULL",
                              (s["n"], json.dumps(s["sec"], ensure_ascii=False), " · ".join(kr["k"]), kr["tut"], kr["min_oran"],
                               json.dumps(kr.get("zaman")), key))
                continue
            mid = next((x["mid"] for x in R if x["mid"]), None)
            mac, lig = isim(mid)
            p = takim_p(R, s["yon"], s["g1"], s["g2"], s["t"])
            c.execute("INSERT INTO s (key, t, iid, mid, mac, lig, dk, g1, g2, yon, n, sec, kural, tut, min_oran, pin, zaman, tip, t_ek) "
                      "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (key, s["t"], iid, mid, mac, lig, s["dk"], s["g1"], s["g2"], s["yon"], s["n"], json.dumps(s["sec"], ensure_ascii=False),
                       " · ".join(kr["k"]), kr["tut"], kr["min_oran"], p, json.dumps(kr.get("zaman")), tip, now))
            if tip == "ana" and s["dk"] < 31:              # 09.12 kullanıcı "Volkano'da deneyelim": maçta 2 gol daha -> Volkano Üst (skor+1.5) oranı
                threading.Thread(target=vk_kaydet, args=(key, mac, s["t"], s["dk"], s["g1"] + s["g2"] + 1.5), daemon=True).start()
            log(f"{'🧪 DENEME' if tip == 'deneme' else '🚦 SİNYAL'} {mac} {s['dk']:.0f}' {s['g1']}-{s['g2']} · {s['yon']} gol · güç {s['n']} · {' · '.join(kr['k'])} · tut %{kr['tut']}")
    c.commit()


def skor_son(iid):
    """en güncel skor + dakika: ucuz_bot skor tablosu ve test_tum tamponu"""
    R = BUF.get(iid) or []
    x = max(R, key=lambda z: z["t"]) if R else None
    out = (x["g1"], x["g2"], x["dk"], x["t"]) if x else None
    try:
        u = sqlite3.connect(f"file:{UCUZ_DB}?mode=ro", uri=True, timeout=10)
        r = u.execute("SELECT t, g1, g2 FROM skor WHERE iid=? ORDER BY t DESC LIMIT 1", (iid,)).fetchone()
        u.close()
        if r and (not out or r[0] > out[3]):
            out = (r[1], r[2], out[2] if out else None, r[0])
    except Exception:
        pass
    return out


def xb_an(mid):
    """7M'deki 1xBet bloğunun EN SON canlı kaydı (skor filtresiz): {'hda': {yas, skor, o:[1,X,2]}, 'ou': {yas, skor, o:[çizgi, üst, alt]}}"""
    import pin7m_canli as P7
    import cok_buro as CB
    import m7
    out = {}
    simdi = datetime.now(timezone.utc)
    for ad_, url, al in (("hda", CB.HDA, ("p1", "p2", "p3")), ("ou", CB.OU, ("p3", "p1", "p2"))):
        try:
            b = P7._get(url.format(mid, int(time.time() * 1000)))
        except Exception:
            continue
        for blk in re.split(r"p\['\d+'\]\s*=\s*", b)[1:]:
            nm = re.search(r"'name':'([^']*)'", blk)
            if not nm or nm.group(1).lower() != "1xbet":
                continue
            en = None
            for e in re.findall(r"\{([^{}]*'dt':[^{}]*)\}", blk):
                g = dict(re.findall(r"'(\w+)':'([^']*)'", e))
                t = m7.t8(g.get("dt"))
                sk = re.findall(r"\d+", g.get("score", ""))
                try:
                    v = [float(g[k]) for k in al]
                except (KeyError, ValueError):
                    continue
                if t and (en is None or t > en[0]):
                    en = (t, f"{sk[0]}-{sk[1]}" if len(sk) >= 2 else "?", v)
            if en:
                out[ad_] = {"yas": int((simdi - en[0]).total_seconds()), "skor": en[1], "o": en[2]}
    return out


def xb_takip(c):
    """yeni sinyallerde 1xBet oranını 0 / 30 / 60 / 120. sn'de kaydet"""
    now = int(time.time())
    for key, mid, t_ek in c.execute("SELECT key, mid, t_ek FROM s WHERE t_ek > ? AND mid IS NOT NULL", (now - max(XB_ANLAR) - 60,)).fetchall():
        var = {r[0] for r in c.execute("SELECT ofs FROM xb WHERE key=?", (key,))}
        gerek = [o for o in XB_ANLAR if o not in var and now - t_ek >= o]
        if not gerek:
            continue
        d = xb_an(mid)
        if not d:
            continue
        o = max(gerek)                                         # geciktiyse en yakın ana yaz, öncekileri atla
        c.execute("INSERT OR IGNORE INTO xb VALUES (?,?,?,?)", (key, o, now, json.dumps(d)))
        for g in gerek:
            if g != o:
                c.execute("INSERT OR IGNORE INTO xb VALUES (?,?,?,?)", (key, g, now, json.dumps({"atla": 1})))
    c.commit()


def ng_sonuc(mac, bas):
    """09.12: Goaloo listesi her gün 05:00'te (TR) sıfırlanıyor -> önceki günün maçları NowGoal veritabanından (ng_match, bitmiş).
    Sıkı eşleştirme: iki takımda da genel olmayan ortak kelime, U19/U21/kadın/rezerv aynı, başlama ±2 saat, tek aday."""
    try:
        import iddaa_ani as IA
        import nowgoal as ng
        ev, dep = mac.split(" - ", 1)
        e, d, ek = IA._norm(ev), IA._norm(dep), IA._ek2(ev) | IA._ek2(dep)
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
            if abs(kt.timestamp() - bas) > 2 * 3600:
                continue
            if (e & IA._norm(h_)) - IA.GENEL and (d & IA._norm(a_)) - IA.GENEL and IA._ek2(h_) | IA._ek2(a_) == ek:
                aday.append((fh, fa))
        return aday[0] if len(aday) == 1 else None
    except Exception:
        return None


def vk_ust(mac, t, dk, cz):
    """Volkano canlı Toplam Gol Üst cz oranı (pazar 18, OVER) ya da None"""
    try:
        import joe
        ev, dep = mac.split(" - ", 1)
        pz = joe._vk_pazarlar(ev, dep, t - 60 * (dk or 0)) or {}
        o = ((pz.get("18") or {}).get(str(float(cz))) or {}).get("OVER")
        return float(o) if o else None
    except Exception:
        return None


KASA0, MIN_BAHIS, P0, P0_AG = 100.0, 1.0, 0.78, 20   # p ön bilgisi: doğrulama sınama %78 (20 sinyal ağırlığında), gerçek karneyle güncellenir


def kasa_durum(c):
    net = c.execute("SELECT COALESCE(SUM(getiri - tutar), 0) FROM kupon WHERE durum IN ('kazandı', 'kaybetti')").fetchone()[0]
    acik = c.execute("SELECT COALESCE(SUM(tutar), 0) FROM kupon WHERE durum='açık'").fetchone()[0]
    return round(KASA0 + net, 2), round(acik, 2)


def p_tahmin(c):
    w, n = c.execute("SELECT COALESCE(SUM(CASE WHEN h + a >= g1 + g2 + 2 THEN 1 ELSE 0 END), 0), COUNT(*) FROM s "
                     "WHERE tip='ana' AND dk < 31 AND h IS NOT NULL").fetchone()
    return (w + P0 * P0_AG) / (n + P0_AG)


def kupon_ac(c, key, mac, g1, g2, cz, o):
    if c.execute("SELECT 1 FROM kupon WHERE key=?", (key,)).fetchone():
        return
    kasa, acik = kasa_durum(c)
    serbest = kasa - acik
    p = p_tahmin(c)
    f = (p * o - 1) / (o - 1) if o > 1 else -1          # Kelly payı
    tutar = round(serbest * f / 2, 2) if f > 0 else 0   # yarım Kelly
    if f > 0:
        tutar = max(MIN_BAHIS, tutar)
    if f <= 0 or serbest < MIN_BAHIS:
        durum, tutar = ("değer yok" if f <= 0 else "kasa yok"), 0
    else:
        tutar = min(tutar, round(serbest, 2)); durum = "açık"
    c.execute("INSERT INTO kupon (key, t, mac, g1, g2, cz, oran, p, tutar, durum, getiri) VALUES (?,?,?,?,?,?,?,?,?,?,0)",
              (key, int(time.time()), mac, g1, g2, cz, o, round(p, 3), tutar, durum))
    log(f"🎫 KUPON {mac} · Üst {cz:g} @{o} · p {p:.2f} · Kelly {f:.2f} · {durum} {tutar} € · kasa {kasa} €")


def kupon_kapat(c, key, h, a):
    k = c.execute("SELECT g1, g2, oran, tutar FROM kupon WHERE key=? AND durum='açık'", (key,)).fetchone()
    if not k:
        return
    kaz = h + a >= k[0] + k[1] + 2
    c.execute("UPDATE kupon SET durum=?, getiri=?, h=?, a=? WHERE key=?",
              ("kazandı" if kaz else "kaybetti", round(k[3] * k[2], 2) if kaz else 0, h, a, key))


def vk_kaydet(key, mac, t, dk, cz):
    o = vk_ust(mac, t, dk, cz)
    try:
        c = sqlite3.connect(DB, timeout=30)
        c.execute("UPDATE s SET vk_cz=?, vk_ust=?, vk_t=? WHERE key=?", (cz, o, int(time.time()), key))
        if o:
            g = c.execute("SELECT g1, g2 FROM s WHERE key=?", (key,)).fetchone()
            kupon_ac(c, key, mac, g[0], g[1], cz, o)
        c.commit(); c.close()
        log(f"   Volkano Üst {cz:g}: {o or 'yok'} · {mac}")
    except Exception as e:
        log("vk_kaydet hata", e)


_gol_ilk = [0]


def gol_izle(c):
    """sinyalden sonraki ilk gol (zaman + kim) ve maç sonucu"""
    import iddaa_skor
    now = int(time.time())
    if not _gol_ilk[0]:                                      # açılışta son 7 gün yeniden (hayalet gol düzeltmesi)
        _gol_ilk[0] = 1
        sor = c.execute("SELECT key, iid, t, g1, g2 FROM s WHERE t > ?", (now - 7 * 86400,)).fetchall()
    else:
        sor = c.execute("SELECT key, iid, t, g1, g2 FROM s WHERE kaz IS NULL AND t > ?", (now - 4 * 3600,)).fetchall()
    for key, iid, t, g1, g2 in sor:
        L = []
        try:
            u = sqlite3.connect(f"file:{UCUZ_DB}?mode=ro", uri=True, timeout=10)
            L = u.execute("SELECT t, g1, g2 FROM skor WHERE iid=? ORDER BY t", (iid,)).fetchall()
            u.close()
        except Exception:
            pass
        if not L:                                            # tek kaynak: ucuz_bot skor tablosu; yoksa test_tum tamponu
            L = [(x["t"], x["g1"], x["g2"]) for x in BUF.get(iid, [])]
        sg = sonraki_gol(L, t, g1, g2, simdi=now)
        c.execute("UPDATE s SET gol_sn=?, gol_yon=? WHERE key=?", (int(sg[0]) if sg else None, sg[1] if sg else None, key))
    for key, iid, yon_, g1, g2, mac, t, dk in c.execute("SELECT key, iid, yon, g1, g2, mac, t, dk FROM s WHERE kaz IS NULL AND t < ?",
                                                         (int(time.time()) - 5400,)).fetchall():
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        if not (r and r[0] is not None) and mac and t > time.time() - 3 * 86400:
            try:                                             # 09.12 kullanıcı: alt liglerde iddaa resmi sonucu yok -> Goaloo (sıkı eşleştirme, bitmiş maç)
                from iddaa_ani import goaloo_sonuc
                r = goaloo_sonuc(mac, t - 60 * ((dk or 0) + (15 if (dk or 0) > 45 else 0)))
            except Exception:
                r = None
        if not (r and r[0] is not None) and mac and t > time.time() - 7 * 86400:
            r = ng_sonuc(mac, t - 60 * ((dk or 0) + (15 if (dk or 0) > 45 else 0)))
        if r and r[0] is not None and r[0] >= g1 and r[1] >= g2:
            kaz = (r[0] > g1) if yon_ == "EV" else (r[1] > g2)
            c.execute("UPDATE s SET h=?, a=?, kaz=? WHERE key=?", (r[0], r[1], int(kaz), key))
            kupon_kapat(c, key, r[0], r[1])
    c.commit()


def sayfa_yaz(c, K):
    now = int(time.time())
    kolon = [d[0] for d in c.execute("SELECT * FROM s LIMIT 0").description]
    A, B, D = [], [], []
    for r in c.execute("SELECT * FROM s WHERE t > ? ORDER BY t DESC", (now - 7 * 86400,)).fetchall():
        x = dict(zip(kolon, r))
        x["sec"] = json.loads(x["sec"] or "[]")
        x["zaman"] = json.loads(x["zaman"] or "null")
        x["saat"] = datetime.fromtimestamp(x["t"], TR).strftime("%H:%M")
        x["gun"] = datetime.fromtimestamp(x["t"], TR).strftime("%d.%m")
        x["yas"] = now - x["t"]
        x["link"] = IDLINK.format(x["iid"])
        ev, dep = (x["mac"].split(" - ", 1) + [""])[:2] if x["mac"] else ("Ev", "Dep")
        x["takim"] = ev if x["yon"] == "EV" else dep
        x["tno"] = 1 if x["yon"] == "EV" else 2
        x["cizgi"] = (x["g1"] if x["yon"] == "EV" else x["g2"]) + 0.5
        x["pin_oran"] = round(1 / x["pin"], 2) if x["pin"] else None
        sk = skor_son(x["iid"]) if x["yas"] < 4 * 3600 else None
        x["simdi"] = f"{sk[0]}-{sk[1]}" if sk else None
        x["simdi_dk"] = int(sk[2]) if sk and sk[2] is not None else None
        if x["gol_sn"] is not None:
            x["gol_dk"] = round(x["gol_sn"] / 60, 1)
        if x["kaz"] is not None or (x["gol_yon"] == x["yon"]):
            x["isik"] = "bitti"
        elif x["gol_yon"] is not None or x["yas"] > SARI_SN or (x["simdi"] and x["simdi"] != f"{x['g1']}-{x['g2']}"):
            x["isik"] = "kirmizi"
        elif x["yas"] > YESIL_SN:
            x["isik"] = "sari"
        else:
            x["isik"] = "yesil"
        x["tip"] = x.get("tip") or "ana"
        x["xb"] = []
        o0 = None
        for ofs, js in c.execute("SELECT ofs, js FROM xb WHERE key=? ORDER BY ofs", (x["key"],)):
            d = json.loads(js)
            if d.get("atla"):
                continue
            h_, u_ = d.get("hda"), d.get("ou")
            sat = {"ofs": ofs, "skor": (h_ or u_ or {}).get("skor"), "yas": (h_ or u_ or {}).get("yas"),
                   "ms": h_["o"][0 if x["yon"] == "EV" else 2] if h_ else None, "cz": u_["o"][0] if u_ else None, "ust": u_["o"][1] if u_ else None}
            if o0 is None:
                o0 = sat
            else:
                sat["ms_d"] = None if not (sat["ms"] and o0["ms"]) else round(sat["ms"] - o0["ms"], 2)
                sat["ust_d"] = None if not (sat["ust"] and o0["ust"]) or sat["cz"] != o0["cz"] else round(sat["ust"] - o0["ust"], 2)
            x["xb"].append(sat)
        if x["kaz"] is None and x["yas"] < 3 * 3600:
            (A if x["tip"] == "ana" else D).append(x)
        else:
            B.append(x)
    def krn(L):
        L = [x for x in L if x["kaz"] is not None]
        k = {"n": len(L), "w": sum(x["kaz"] for x in L)}
        pr = [x for x in L if x["pin"]]
        k["roi"] = round(100 * sum((MARJ / x["pin"] - 1) if x["kaz"] else -1 for x in pr) / len(pr)) if pr else None
        return k
    kd = krn([x for x in B if x["tip"] == "deneme"])
    B_ana = [x for x in B if x["tip"] == "ana"]
    biten = [x for x in B_ana if x["kaz"] is not None]
    kr = {"n": len(biten), "w": sum(x["kaz"] for x in biten)}
    pr = [x for x in biten if x["pin"]]
    kr["roi"] = round(100 * sum((MARJ / x["pin"] - 1) if x["kaz"] else -1 for x in pr) / len(pr)) if pr else None
    # 09.12: "maçta 2 gol daha" karnesi (0-30' güçlü) — Volkano oranıyla
    G2 = [x for x in biten if x["dk"] < 31 and x.get("h") is not None]
    kr["g2_n"] = len(G2); kr["g2_w"] = sum(1 for x in G2 if x["h"] + x["a"] >= x["g1"] + x["g2"] + 2)
    V2 = [x for x in G2 if x.get("vk_ust")]
    kr["g2_vn"] = len(V2)
    kr["g2_vroi"] = round(100 * sum((x["vk_ust"] - 1) if x["h"] + x["a"] >= x["g1"] + x["g2"] + 2 else -1 for x in V2) / len(V2)) if V2 else None
    gl = [x for x in biten if x["kaz"] and x["gol_yon"] == x["yon"] and x["gol_sn"] is not None]
    kr["gol10"] = round(100 * sum(x["gol_sn"] <= 600 for x in gl) / len(gl)) if gl else None
    yas = None
    try:
        yas = int(time.time() - os.path.getmtime(TT))
    except OSError:
        pass
    kasa, acik = kasa_durum(c)
    KL = []
    for r_ in c.execute("SELECT k.key, k.t, k.mac, k.g1, k.g2, k.cz, k.oran, k.p, k.tutar, k.durum, k.getiri, k.h, k.a, s.lig "
                        "FROM kupon k LEFT JOIN s ON s.key = k.key ORDER BY k.t DESC LIMIT 80"):
        KL.append(dict(zip(("key", "t", "mac", "g1", "g2", "cz", "oran", "p", "tutar", "durum", "getiri", "h", "a", "lig"), r_),
                       saat=datetime.fromtimestamp(r_[1], TR).strftime("%d.%m %H:%M")))
    bt = [k for k in KL if k["durum"] in ("kazandı", "kaybetti")]
    yat = sum(k["tutar"] for k in bt)
    kup = {"kasa": kasa, "acik": acik, "serbest": round(kasa - acik, 2), "net": round(kasa - KASA0, 2), "n": len(bt),
           "w": sum(1 for k in bt if k["durum"] == "kazandı"), "roi": round(100 * sum(k["getiri"] - k["tutar"] for k in bt) / yat, 1) if yat else None,
           "p": round(100 * p_tahmin(c)), "L": KL}
    out = {"t": now, "aktif": A, "deneme": D, "biten": B[:80], "karne": kr, "kupon": kup, "karne_d": kd, "calisan": K.get("calisan", []), "kural_t": K.get("t"),
           "n_aday": K.get("n_sinyal"), "n_mac": K.get("n_mac"), "veri_yas": yas, "canli": len(BUF)}
    tmp = SON + ".tmp"
    json.dump(out, open(tmp, "w"), ensure_ascii=False)
    os.replace(tmp, SON)


def calis():
    c = db()
    K = json.load(open(KURAL)) if os.path.exists(KURAL) else {}
    durum_ = {"K": K, "calisiyor": False}

    def yenile():
        durum_["calisiyor"] = True
        try:
            durum_["K"] = analiz()
        except Exception:
            log("analiz hata", traceback.format_exc()[-400:])
        durum_["calisiyor"] = False

    if not K or time.time() - K.get("t", 0) > 12 * 3600:
        threading.Thread(target=yenile, daemon=True).start()
    log(f"başladı · çalışan parametre {len(K.get('calisan', []))}")
    son_an = time.time()
    while True:
        try:
            if time.time() - durum_["K"].get("t", 0) > 12 * 3600 and not durum_["calisiyor"] and time.time() - son_an > 3600:
                son_an = time.time()
                threading.Thread(target=yenile, daemon=True).start()
            tur(c, durum_["K"])
            xb_takip(c)
            gol_izle(c)
            sayfa_yaz(c, durum_["K"])
        except Exception:
            log("tur hata", traceback.format_exc()[-600:])
        time.sleep(10)


def sayfa():
    try:
        return json.load(open(SON))
    except Exception:
        return {"aktif": [], "biten": [], "karne": {}, "calisan": [], "hata": "veri yok (servis çalışıyor mu?)"}


if __name__ == "__main__":
    ne = sys.argv[1] if len(sys.argv) > 1 else "analiz"
    calis() if ne == "calis" else analiz()
