"""29.12 kullanıcı: Uzlaşı basket MAÇ ÖNCESİ — iddaa maç toplamı çizgisi vs Flashscore büroları (GB/DE/PL ~20 büro) + 1xBet. SADECE KAYIT.
Her maç için 3 an (kullanıcıya söylendi): ~3 saat önce (2.5–3.5 sa), ~1 saat önce (45–75 dk), son (≤12 dk). Her pencerede bir kez.
Gerçek çizgi (Alt/Üst %50) uzlasi_basket.medyan ile; uzlaşı = medyan. Sonuç: iddaa_yuzde_basket.db 'sonuc' (iddaa iid ile).
  python3 on_basket.py calis   (5 dk'da bir tur)  ·  python3 on_basket.py rapor"""
import json, os, sqlite3, sys, time, traceback, urllib.request
from statistics import median
KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
import uzlasi_basket as UB

DB = os.path.join(KOK, "data", "on_basket.db")
SONUC_DB = os.path.join(KOK, "data", "iddaa_yuzde_basket.db")
IDD = "https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0"
FS_GUN = ("https://global.flashscore.ninja/2/x/feed/f_3_0_3_en_1", "https://global.flashscore.ninja/2/x/feed/f_3_1_3_en_1")
PENCERE = (("3sa", 2.5 * 3600, 3.5 * 3600), ("1sa", 45 * 60, 75 * 60), ("son", 0, 12 * 60))
TUR_SN = 300


def log(*a):
    print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS snap (iid INTEGER, pencere TEXT, t INTEGER, ko INTEGER, mac TEXT, lig TEXT, cizgi REAL, ust REAL, alt REAL,
                 m_idd REAL, m_uz REAL, fark REAL, n INTEGER, ayni INTEGER, buro TEXT, PRIMARY KEY (iid, pencere))""")
    return c


def fs_bulten():
    """Flashscore bugün + yarın başlamamış basket maçları -> [(ev, dep, eventId)]"""
    out = []
    for u in FS_GUN:
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UB.FS_H), timeout=15) as f:
                t = f.read().decode("utf-8", "replace")
        except Exception:
            continue
        x = {}
        for p in t.split("¬") + ["~AA÷"]:
            k, _, v = p.partition("÷")
            if k == "~AA":
                if x.get("AB") == "1" and x.get("AE") and x.get("AF"):
                    out.append((x["AE"], x["AF"], x["id"]))
                x = {"id": v}
            elif k in ("AB", "AE", "AF"):
                x[k] = v
    return out


def iddaa_bulten():
    import ucuz_bot as U
    E = U.SI.get(IDD, timeout=20).json().get("data", {}).get("events", []) or []
    out = []
    for e in E:
        try:
            ko = float(e.get("d") or 0); ko = ko / 1000 if ko > 1e12 else ko
        except (TypeError, ValueError):
            continue
        P = []
        for m in e.get("m") or []:
            if m.get("st") != 114:
                continue
            o = {str(x.get("n")).strip(): x.get("odd") for x in (m.get("o") or [])}
            try:
                P.append((float(str(m.get("sov")).replace(",", ".")), float(o["Üst"]), float(o["Alt"])))
            except (KeyError, TypeError, ValueError):
                continue
        if P:
            out.append({"iid": e["i"], "ev": e.get("hn") or "", "dep": e.get("an") or "", "lig": str(e.get("ci") or ""), "ko": int(ko), "tp": P})
    return out


def tur(c):
    now = time.time()
    I = [x for x in iddaa_bulten() if any(a <= x["ko"] - now <= b for _, a, b in PENCERE)]
    if not I:
        log("pencerede iddaa maçı yok"); return
    FSB = fs_bulten()
    n = 0
    for x in I:
        pen = next(p for p, a, b in PENCERE if a <= x["ko"] - now <= b)
        if c.execute("SELECT 1 FROM snap WHERE iid=? AND pencere=?", (x["iid"], pen)).fetchone():
            continue
        fe = UB._bul(x["ev"], x["dep"], FSB)
        FS = UB.fs_tp(fe) if fe else {}
        M = {ad: UB.medyan(P) for ad, P in FS.items()}
        M = {k: v for k, v in M.items() if v is not None}
        mi = UB.medyan(x["tp"])
        if mi is None or len(M) < 3:
            continue
        mu = median(M.values()); fark = round(mu - mi, 1)
        ayni = sum(1 for v in M.values() if (v - mi) * (1 if fark > 0 else -1) >= UB.MIN_TEK)
        L, u, a = min(x["tp"], key=lambda z: abs(z[1] - z[2]))
        c.execute("INSERT OR IGNORE INTO snap VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (x["iid"], pen, int(now), x["ko"], f"{x['ev']} - {x['dep']}", x["lig"], L, u, a, mi, mu, fark, len(M), ayni, json.dumps(M)[:1500]))
        n += 1
    c.commit()
    log(f"pencerede iddaa {len(I)} · Flashscore bülten {len(FSB)} · yeni kayıt {n}")


def rapor():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    S = {}
    if os.path.exists(SONUC_DB):
        s2 = sqlite3.connect(f"file:{SONUC_DB}?mode=ro", uri=True)
        S = {i: (h, a) for i, h, a in s2.execute("SELECT iid, ev, dep FROM sonuc WHERE ev IS NOT NULL")}
    R = c.execute("SELECT iid, pencere, cizgi, ust, alt, fark, n, ayni FROM snap").fetchall()
    print(f"kayıt {len(R)} · maç {len({r[0] for r in R})} · sonuçlanan maç {len({r[0] for r in R} & set(S))}")
    for pen in ("3sa", "1sa", "son"):
        X = [r for r in R if r[1] == pen and r[0] in S]
        if not X:
            continue
        print(f"\n== {pen} önce · {len(X)} maç")
        for ad, f in (("hepsi |fark|<3", lambda r: abs(r[5]) < 3), ("fark 3-5", lambda r: 3 <= abs(r[5]) < 5), ("fark 5+", lambda r: abs(r[5]) >= 5),
                      ("fark 3+ ve büroların %80'i aynı yönde", lambda r: abs(r[5]) >= 3 and r[7] >= 0.8 * r[6])):
            Y = [r for r in X if f(r)]
            Y = [r for r in Y if sum(S[r[0]]) != r[2]]
            if not Y:
                continue
            # uzlaşı yönü iddaa'nın ana çizgisinde: fark>0 Üst, <0 Alt (|fark|<3 satırında da yön bilgisi için)
            k = lambda r: (sum(S[r[0]]) > r[2]) if r[5] > 0 else (sum(S[r[0]]) < r[2])
            w = sum(k(r) for r in Y); roi = sum(((r[3] if r[5] > 0 else r[4]) - 1) if k(r) else -1 for r in Y)
            print(f"  {ad:38} {len(Y):4} · uzlaşı yönü tuttu %{100*w/len(Y):.0f} · iddaa ROI {100*roi/len(Y):+.1f}%")


def calis():
    c = db()
    log("başladı · pencereler 3sa / 1sa / son · tur 5 dk")
    while True:
        t0 = time.time()
        try:
            tur(c)
        except Exception:
            traceback.print_exc()
        time.sleep(max(30, TUR_SN - (time.time() - t0)))


if __name__ == "__main__":
    {"calis": calis, "rapor": rapor, "tara": lambda: tur(db())}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
