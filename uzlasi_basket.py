"""28.12 kullanıcı: Uzlaşı × iddaa — BASKETBOL. SADECE KAYIT (bahis yok).
Uzlaşı kaynağı: NowGoal uygulama API'si (ng_basket.py) — canlı 2 yollu MS ~20-30 büro, toplam sayı ~7-10 büro.
iddaa: canlı basket bülteni (basket_bot ile aynı uç) — MS (2 seçenek) + maç toplamı (st 140, ana çizgi).
Ayarlar (kullanıcıya bildirildi):
  TUR 30 sn · MS en az 10 büro · Toplam: iddaa'nın çizgisiyle AYNI çizgide en az 5 büro ·
  uzlaşı = büroların marjsız ihtimallerinin MEDYANI (bayat tek büro ortalamayı bozmasın) ·
  sinyal: iddaa marjsız ihtimali uzlaşının en az %10 üstünde (fark = iddaa/uzlaşı − 1 ≥ 0.10) ·
  aynı maç + pazar + seçenek + skor bir kez · sonuç Volkano sonuç servisinden (Betradar), başlamadan 3 sa sonra
  python3 uzlasi_basket.py calis · tara · rapor"""
import difflib, json, os, re, sqlite3, sys, time, traceback, urllib.request
from statistics import median
KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
import ng_basket as NG

DB = os.path.join(KOK, "data", "iddaa_uzlasi_basket.db")
EVENTS = "https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true"
DETAY = "https://sportsbookv2.iddaa.com/sportsbook/event/{}"
TUR_SN, MIN_MS, MIN_AU, ESIK = 30, 10, 5, 0.10
NGM = {}          # NowGoal id -> {"ev","dep","lig","t"}
ESL = {}          # iddaa iid -> NowGoal id (ya da None)


def log(*a):
    print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


def _sess():
    import ucuz_bot as U
    return U.SI


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS s (iid INTEGER, ngid INTEGER, pazar TEXT, sec TEXT, t INTEGER, mac TEXT, lig TEXT, se INTEGER, sd INTEGER,
                 cizgi REAL, idd REAL, p_idd REAL, p_uz REAL, fark REAL, n INTEGER, bri TEXT, ko INTEGER, h INTEGER, a INTEGER, PRIMARY KEY (iid, pazar, sec, se, sd))""")
    return c


def _norm(s):
    s = re.sub(r"\((w|women|u\d+)\)", "", (s or "").lower())
    s = re.sub(r"[^a-z0-9ğüşıöç ]", " ", s)
    return " ".join(w for w in s.split() if w not in {"bc", "bk", "kk", "basket", "basketball", "club", "the", "fc", "sk"})


def _benz(a, b):
    a, b = _norm(a), _norm(b)
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0


def ng_takip():
    """canlı değişen maçları topla, yeni olanların adını bir kez çek"""
    try:
        for mid in NG.canli_degisen():
            if mid not in NGM:
                try:
                    L = [x for x in NG.baslik(mid) if not x.startswith("/files") and re.search(r"[A-Za-z]", x)]
                    say = {}
                    for x in L:
                        say[x] = say.get(x, 0) + 1
                    tak = [x for x in dict.fromkeys(L) if say[x] >= 4][:2]
                    if len(tak) == 2:
                        NGM[mid] = {"ev": tak[0], "dep": tak[1], "t": time.time()}
                except Exception:
                    NGM[mid] = None
            elif NGM[mid]:
                NGM[mid]["t"] = time.time()
    except Exception as e:
        log("NowGoal canlı liste hata", repr(e)[:120])
    for mid in [k for k, v in NGM.items() if v and time.time() - v["t"] > 4 * 3600]:
        NGM.pop(mid, None)


def esle(iid, ev, dep):
    if ESL.get(iid):
        return ESL[iid]
    en = None
    for mid, v in NGM.items():
        if not v:
            continue
        a, b = _benz(ev, v["ev"]), _benz(dep, v["dep"])
        if min(a, b) >= 0.45 and (a + b) / 2 >= 0.6 and (en is None or a + b > en[0]):
            en = (a + b, mid)
    if en:
        ESL[iid] = en[1]
    return en[1] if en else None          # eşleşmeyen tekrar denenir (NowGoal listesi doldukça)


def _nv(o1, o2):
    a, b = 1 / o1, 1 / o2
    return a / (a + b)


def idd_pazar(d):
    """iddaa canlı: MS (2 seçenek '1'/'2', çizgisiz) ve maç toplamı st 140 (açık, ana çizgi = oranları en yakın olan)"""
    ms = au = None
    for m in d.get("m", []) or []:
        if m.get("s") != 1:
            continue
        o = {str(x.get("n")).strip(): x.get("odd") for x in (m.get("o") or [])}
        try:
            if ms is None and set(o) == {"1", "2"} and not m.get("sov"):
                ms = (float(o["1"]), float(o["2"]))
            if m.get("st") == 140 and o.get("Alt") and o.get("Üst"):
                L, al, us = float(str(m.get("sov")).replace(",", ".")), float(o["Alt"]), float(o["Üst"])
                if au is None or abs(al - us) < abs(au[1] - au[2]):
                    au = (L, al, us)
        except (TypeError, ValueError):
            continue
    return ms, au


def tur(c=None):
    S = _sess()
    ng_takip()
    E = [e for e in (S.get(EVENTS, timeout=15).json().get("data", {}).get("events", []) or []) if e.get("il")]
    n_es = n_sin = 0
    for e in E:
        iid, ev, dep = e.get("i"), e.get("hn") or "", e.get("an") or ""
        mid = esle(iid, ev, dep)
        if not mid:
            continue
        n_es += 1
        try:
            d = S.get(DETAY.format(iid), timeout=10).json().get("data") or {}
            sc = d.get("sc") or {}
            se, sd = int((sc.get("ht") or {}).get("c") or 0), int((sc.get("at") or {}).get("c") or 0)
            ms, au = idd_pazar(d)
            S_ = []
            if ms:
                B = [_nv(a, b) for a, b in NG.oran_ms(mid).values() if a > 1 and b > 1]
                if len(B) >= MIN_MS:
                    pu, pi = median(B), _nv(*ms)
                    for sec, p_i, p_u, o in (("1", pi, pu, ms[0]), ("2", 1 - pi, 1 - pu, ms[1])):
                        S_.append(("MS", sec, None, o, p_i, p_u, len(B)))
            if au:
                L, al, us = au
                B = [_nv(u, a) for (cz, u, a) in NG.oran_au(mid).values() if cz == L and u > 1 and a > 1]
                if len(B) >= MIN_AU:
                    pu, pi = median(B), _nv(us, al)
                    S_.append(("AU", f"{L:g} Üst", L, us, pi, pu, len(B)))
                    S_.append(("AU", f"{L:g} Alt", L, al, 1 - pi, 1 - pu, len(B)))
            for pz, sec, L, o, p_i, p_u, n in S_:
                fark = p_i / p_u - 1 if p_u > 0 else 0
                if c is None:
                    print(f"  {ev} - {dep} {se}-{sd} {pz} {sec} @{o} iddaa %{100*p_i:.0f} uzlaşı %{100*p_u:.0f} fark {100*fark:+.0f}% ({n} büro)")
                if fark >= ESIK and c is not None:
                    cur = c.execute("INSERT OR IGNORE INTO s (iid, ngid, pazar, sec, t, mac, lig, se, sd, cizgi, idd, p_idd, p_uz, fark, n, bri, ko) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                    (iid, mid, pz, sec, int(time.time()), f"{ev} - {dep}", str(e.get("ci") or ""), se, sd, L, o, round(p_i, 4), round(p_u, 4),
                                     round(fark, 4), n, str(e.get("bri") or ""), int(float(e.get("d") or 0) / (1000 if float(e.get("d") or 0) > 1e12 else 1))))
                    if cur.rowcount:
                        n_sin += 1
                        log("SİNYAL", f"{ev} - {dep}", f"{se}-{sd}", pz, sec, f"@{o}", f"iddaa %{100*p_i:.0f} uzlaşı %{100*p_u:.0f} (+%{100*fark:.0f}, {n} büro)")
        except Exception as ex:
            log("maç hata", ev, "-", dep, repr(ex)[:120])
    if c is not None:
        c.commit()
    log(f"iddaa canlı {len(E)} · NowGoal canlı {sum(1 for v in NGM.values() if v)} · eşleşen {n_es} · yeni sinyal {n_sin}")


def sonuclandir(c):
    for bri, ko in c.execute("SELECT DISTINCT bri, ko FROM s WHERE h IS NULL AND bri<>'' AND ko < ?", (time.time() - 3 * 3600,)).fetchall():
        try:
            r = urllib.request.Request(f"https://sportfeedresultsapi.xtreme.bet/api/public/Results/Sport/sr:match:{bri}", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(r, timeout=15) as f:
                P = (json.loads(f.read().decode("utf-8")) or {}).get("periods") or []
            ft = next(((int(x["homeScore"]), int(x["awayScore"])) for x in P if x.get("type") == 100), None)
            if ft:
                c.execute("UPDATE s SET h=?, a=? WHERE bri=?", (ft[0], ft[1], bri))
        except Exception:
            pass
    c.commit()


def kazandi(pz, sec, h, a):
    if pz == "MS":
        return h > a if sec == "1" else a > h
    L, y = sec.split()
    return (h + a > float(L)) if y == "Üst" else (h + a < float(L))


def rapor():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    R = c.execute("SELECT pazar, sec, idd, p_uz, fark, h, a FROM s").fetchall()
    B = [r for r in R if r[5] is not None]
    print(f"sinyal {len(R)} · biten {len(B)}")
    for ad, f in (("Hepsi", lambda r: True), ("MS", lambda r: r[0] == "MS"), ("Toplam", lambda r: r[0] == "AU"),
                  ("Fark %10-20", lambda r: r[4] < .2), ("Fark %20+", lambda r: r[4] >= .2)):
        X = [r for r in B if f(r)]
        if X:
            w = sum(kazandi(r[0], r[1], r[5], r[6]) for r in X)
            roi = sum((r[2] - 1) if kazandi(r[0], r[1], r[5], r[6]) else -1 for r in X)
            print(f"  {ad:12} {len(X):4} · tuttu %{100*w/len(X):.0f} (uzlaşı bekl. %{100*sum(r[3] for r in X)/len(X):.0f}) · iddaa ROI {100*roi/len(X):+.1f}%")


def calis():
    c = db()
    son = 0
    while True:
        t0 = time.time()
        try:
            tur(c)
            if time.time() - son > 900:
                son = time.time(); sonuclandir(c)
        except Exception:
            traceback.print_exc()
        time.sleep(max(5, TUR_SN - (time.time() - t0)))


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "tara"
    {"tara": lambda: ([ (ng_takip(), time.sleep(5)) for _ in range(8)], tur(None)), "calis": calis, "rapor": rapor}[k]()
