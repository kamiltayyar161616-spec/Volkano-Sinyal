"""BasketOracle model ↔ piyasa KAYDI (30.12, kullanıcı onayı "Kur"). SADECE KAYIT, bahis yok, tahmini etkilemez.
Ayarlar: maç başlamadan ~30 dk önce BİR kez (35-10 dk arası ilk başarılı deneme) · tur 5 dk · maçlar arası 1 sn
  python3 piyasa_test.py calis · python3 piyasa_test.py rapor"""
import datetime, glob, json, os, sqlite3, sys, time, traceback
from statistics import mean, median
D = os.environ.get("BO_KLASOR", "/root/sofa-proxy")
sys.path.insert(0, D)
import basketball_api as B, piyasa as P, value_hunting_basket as V
B._isci_baslat = lambda: None                               # veri işçisi sitede zaten çalışıyor, ikincisi açılmaz
DB = os.path.join(D, "piyasa_test.db")
ILK, SON, TUR, ARA = 35 * 60, 10 * 60, 300, 1
ALAN = "mid t ko lig ev dep mp mf mt buro sirket ms_p o1 o2 ah_g ah_c ah1 ah2 ou_g ou_c ou1 ou2".split()


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute(f"CREATE TABLE IF NOT EXISTS k (mid TEXT PRIMARY KEY, {', '.join(ALAN[1:])})")
    return c


def log(*a):
    print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


def tur(c):
    bugun = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=B.TZ_OFFSET)
    F = [m for d in (-1, 0, 1) for m in B.get_fixtures_by_date((bugun + datetime.timedelta(days=d)).strftime("%Y-%m-%d"))]
    now = time.time()
    A = [m for m in F if m["status"] == "upcoming" and SON <= m["timestamp"] - now <= ILK]
    n = yok = 0
    for m in A:
        if c.execute("SELECT 1 FROM k WHERE mid=?", (str(m["match_id"]),)).fetchone():
            continue
        try:
            g = B.get_match_data(m["home_id"], m["away_id"], m["league_key"])
            if not g["home_general"] or not g["away_general"]:
                yok += 1; continue
            r = V.run_value_hunting(g["home_general"], g["home_venue"], g["away_general"], g["away_venue"])
            p = P.piyasa(m["match_id"], m["home_team"], m["away_team"], m["timestamp"])
            if not p.get("var"):
                yok += 1; continue
            ms, ah, ou = p.get("ms") or {}, p.get("ah") or {}, p.get("ou") or {}
            sa, so = ah.get("sirket") or {}, ou.get("sirket") or {}
            c.execute(f"INSERT OR IGNORE INTO k VALUES ({','.join('?' * len(ALAN))})",
                      (str(m["match_id"]), int(time.time()), m["timestamp"], m["league"], m["home_team"], m["away_team"],
                       round(100 * r["prob_home"] / (r["prob_home"] + r["prob_away"]), 1), r["spread"], r["exp_total"], p["buro"], p["sirket"],
                       ms.get("p"), ms.get("o1"), ms.get("o2"), ah.get("gercek"), sa.get("cizgi"), sa.get("o1"), sa.get("o2"),
                       ou.get("gercek"), so.get("cizgi"), so.get("o1"), so.get("o2")))
            c.commit(); n += 1
        except Exception:
            traceback.print_exc()
        time.sleep(ARA)
    log(f"bülten {len(F)} · penceredeki maç {len(A)} · yeni kayıt {n} · piyasa/geçmiş yok {yok}")


def rapor():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    R = [dict(zip(ALAN, r)) for r in c.execute(f"SELECT {','.join(ALAN)} FROM k ORDER BY ko")]
    M = []
    for r in R:
        try:
            a = json.load(open(os.path.join(B.KLASOR, r["mid"] + ".json")))
        except Exception:
            continue
        if a.get("state") == -1 and a.get("h") is not None and a.get("a") is not None:
            M.append(dict(r, f=a["h"] - a["a"], top=a["h"] + a["a"]))
    print(f"kayıt {len(R)} · sonuçlanan {len(M)}")
    if not M:
        return
    orta = median(m["ko"] for m in M)
    net = lambda o, k: (o - 1) * .88 if k else -1
    yz = lambda L: f"{100 * mean(L):+.0f}%" if L else "-"

    def tablo(ad, S, kova, birim):
        """S: (ko, |ayrışma|, model tarafı tuttu, model tarafı oranı, piyasa tarafı oranı)"""
        print(f"\n== {ad} · {len(S)} maç\n  {'ayrışma':>8}   maç  model tarafı   modeli oyna (eski/yeni)     piyasayı oyna (eski/yeni)")
        for lo, hi in kova:
            Y = [y for y in S if lo <= y[1] < hi]
            if Y:
                T = [[(y[0], net(y[3 + i], y[2] == (i == 0))) for y in Y if y[3 + i]] for i in (0, 1)]
                y2 = [f"{yz([x for _, x in t])} ({yz([x for k, x in t if k < orta])}/{yz([x for k, x in t if k >= orta])})" for t in T]
                print(f"  {(f'{lo}-{hi}' if hi < 999 else f'{lo}+') + birim:>8} {len(Y):5}   %{100 * mean(y[2] for y in Y):<4.0f}          {y2[0]:27} {y2[1]}")

    K = ((0, 3), (3, 6), (6, 10), (10, 15), (15, 18), (18, 999))
    S = []
    for m in M:
        if m["ou_g"] is not None and m["ou_c"] is not None and m["top"] != m["ou_c"] and m["mt"] != m["ou_g"]:
            u = m["mt"] > m["ou_g"]; S.append((m["ko"], abs(m["mt"] - m["ou_g"]), (m["top"] > m["ou_c"]) == u, m["ou1"] if u else m["ou2"], m["ou2"] if u else m["ou1"]))
    tablo("TOPLAM (sayı)", S, K, "")
    S = []
    for m in M:
        if m["ah_g"] is not None and m["ah_c"] is not None and m["f"] + m["ah_c"] != 0 and m["mf"] + m["ah_g"] != 0:
            e = m["mf"] + m["ah_g"] > 0; S.append((m["ko"], abs(m["mf"] + m["ah_g"]), (m["f"] + m["ah_c"] > 0) == e, m["ah1"] if e else m["ah2"], m["ah2"] if e else m["ah1"]))
    tablo("HANDİKAP (sayı)", S, K, "")
    S = []
    for m in M:
        if m["ms_p"] is not None and m["f"] != 0 and m["mp"] != m["ms_p"]:
            e = m["mp"] > m["ms_p"]; S.append((m["ko"], abs(m["mp"] - m["ms_p"]), (m["f"] > 0) == e, m["o1"] if e else m["o2"], m["o2"] if e else m["o1"]))
    tablo("KAZANAN (puan)", S, ((0, 5), (5, 10), (10, 15), (15, 25), (25, 999)), "")
    print("\nKural: bir satır en az 100 maç, vergiden sonra artı ve iki yarıda da artı olmadan kullanılmaz.")


def calis():
    c = db(); log("başladı · maçtan 35-10 dk önce bir kez · tur 5 dk")
    while True:
        t0 = time.time()
        try:
            tur(c)
        except Exception:
            traceback.print_exc()
        time.sleep(max(30, TUR - (time.time() - t0)))


if __name__ == "__main__":
    {"calis": calis, "rapor": rapor, "tara": lambda: tur(db())}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
