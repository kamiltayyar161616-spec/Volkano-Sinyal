"""SAHA "Birebir Değişim" sayfasının işçisi (31.12, kullanıcı: "sahaya ekleyelim, dinamik, her değişimde yeniden hesaplamalı, yüksek değişimleri ayrı göstersin"). SADECE GÖSTERİR, bahis yok.
Ayarlar: başlamasına 24 saatten az kalan maçlar · iddaa kaydına 60 sn'de bir bakar, maç sonucu oranı değiştiyse yeniden hesaplar, maç başlayana kadar · yüksek değişim = 1, X ya da 2'den biri ilk orana göre ≥%10
Geçmiş: favorinin ilk->şimdi oranı virgülüne kadar aynı olan maçlar (izlenen bütün bürolar, maç başına 1); tablo 6 saatte bir yenilenir · 10 maçtan azsa "geçmişi az"
Volkano oranı: iddaa değişince, ayrıca son 2 saatte 10 dk'da bir (öncesinde 60 dk'da bir). Her değişim d tablosuna yazılır (kaç dakika kala daha doğru sorusu için).
  python3 birebir_canli.py calis · rapor"""
import json, os, sqlite3, sys, time, traceback
KOK = os.environ.get("K", os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, KOK)
from birebir_takip import oranlar, ro
D = os.path.join(KOK, "data"); DB, GDB = os.path.join(D, "birebir_canli.db"), os.path.join(D, "birebir_gecmis.db")
UFUK, TUR, YUKSEK, EN_AZ, GYAS = 86400, 60, .10, 10, 21600


def db():
    c = sqlite3.connect(DB, timeout=30); c.row_factory = sqlite3.Row; c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE IF NOT EXISTS m (iid INTEGER PRIMARY KEY, ko INTEGER, ev TEXT, dep TEXT, ilk TEXT, son TEXT, t INTEGER, nd INTEGER DEFAULT 0, g TEXT, gt INTEGER, vk TEXT, vt INTEGER DEFAULT 0, h INTEGER, a INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS d (iid INTEGER, t INTEGER, dk INTEGER, son TEXT, g TEXT, PRIMARY KEY (iid, t))"); return c


def gecmis_kur():
    """nowgoal.db -> (yön, açılış, kapanış) başına toplamlar"""
    tmp = GDB + ".yeni"
    for u in ("", "-journal"):
        if os.path.exists(tmp + u): os.remove(tmp + u)
    n = ro("nowgoal.db"); kol = {x[1] for x in n.execute("PRAGMA table_info(ng_match)")}; oj = "odds_json" if "odds_json" in kol else "NULL"
    w = sqlite3.connect(tmp); w.execute("PRAGMA synchronous=OFF"); w.execute("CREATE TABLE r (y, o, c, mid, h, a, p1, px, p2, PRIMARY KEY (y, o, c, mid)) WITHOUT ROWID"); L, say = [], 0
    for mid, o_js, mk, h, a in n.execute(f"SELECT mid, {oj}, market_json, ft_h, ft_a FROM ng_match WHERE ft_h IS NOT NULL AND ft_a IS NOT NULL"):
        try:
            of = json.loads(o_js) if o_js else None
            if not (of and of.get("watch")): of = (json.loads(mk) or {}).get("odds") if mk else None
            say += 1
            for x in ((of or {}).get("watch") or {}).values():
                o, q = x.get("o"), x.get("c")
                if not o or not q or not all(q[:3]): continue
                q = [float(v) for v in q[:3]]; s = sum(1 / v for v in q); p = [1 / v / s for v in q]
                L += [(y, round(float(o[y]) * 100), round(q[y] * 100), mid, h, a, *p) for y in (0, 2) if o[y]]
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError): continue
        if len(L) > 20000: w.executemany("INSERT OR IGNORE INTO r VALUES (?,?,?,?,?,?,?,?,?)", L); L = []
    w.executemany("INSERT OR IGNORE INTO r VALUES (?,?,?,?,?,?,?,?,?)", L)
    w.execute("CREATE TABLE g AS SELECT y, o, c, COUNT(*) n, SUM(h>a) d1, SUM(h=a) dx, SUM(h<a) d2, SUM(p1) p1, SUM(px) px, SUM(p2) p2, SUM(h+a>1) u15, SUM(h+a>2) u25 FROM r GROUP BY y, o, c")
    w.execute("DROP TABLE r"); w.execute("CREATE UNIQUE INDEX gi ON g (y, o, c)"); w.commit(); w.execute("VACUUM"); w.close(); os.replace(tmp, GDB)
    print(time.strftime("%d.%m %H:%M", time.gmtime(time.time() + 10800)), "geçmiş tablo yenilendi:", say, "maç", flush=True)


def bak(ilk, son):
    y = 0 if son[0] <= son[2] else 2
    r = sqlite3.connect(f"file:{GDB}?mode=ro", uri=True).execute("SELECT n, d1, dx, d2, p1, px, p2, u15, u25 FROM g WHERE y=? AND o=? AND c=?", (y, round(ilk[y] * 100), round(son[y] * 100))).fetchone()
    return {"y": y, "n": r[0], "d": list(r[1:4]), "b": [round(v, 1) for v in r[4:7]], "u15": r[7], "u25": r[8]} if r else {"y": y, "n": 0}


def tur(c):
    now = int(time.time()); gm = os.path.getmtime(GDB) if os.path.exists(GDB) else 0
    if now - gm > GYAS: gecmis_kur(); gm = os.path.getmtime(GDB)
    y = ro("iddaa_yuzde.db"); E = {r["iid"]: r for r in c.execute("SELECT * FROM m WHERE ko > ?", (now,))}; J = lambda x: json.dumps(x, ensure_ascii=False)
    for iid, ev, dep, ko in y.execute("SELECT iid, ev, dep, ko FROM mac WHERE ko > ? AND ko <= ?", (now, now + UFUK)).fetchall():
        i, s = oranlar(y, iid)
        if not i or not s: continue
        e = E.get(iid); yeni = not e or json.loads(e["son"]) != s
        if e and not yeni and e["gt"] >= gm and e["ko"] == ko: continue
        g = J(bak(i, s))
        if not e: c.execute("INSERT INTO m (iid, ko, ev, dep, ilk, son, t, g, gt) VALUES (?,?,?,?,?,?,?,?,?)", (iid, ko, ev, dep, J(i), J(s), now, g, now))
        else: c.execute("UPDATE m SET ko=?, son=?, t=?, nd=nd+?, g=?, gt=?, vt=? WHERE iid=?", (ko, J(s), now if yeni else e["t"], int(yeni), g, now, 0 if yeni else e["vt"], iid))
        if yeni: c.execute("INSERT OR REPLACE INTO d VALUES (?,?,?,?,?)", (iid, now, (ko - now) // 60, J(s), g))
        c.commit()
    from acilis_oran import volkano
    for r in c.execute("SELECT iid, ev, dep, ko, vt FROM m WHERE ko > ? ORDER BY ko", (now,)).fetchall():
        if now - r["vt"] < (600 if r["ko"] - now < 7200 else 3600): continue
        if time.time() - now > 150: break                                      # kalanlar sonraki turda
        try: V = volkano(r["ev"], r["dep"], r["ko"])
        except Exception as ex: V = None; print("Volkano", type(ex).__name__, str(ex)[:80], flush=True)
        c.execute("UPDATE m SET vk=?, vt=? WHERE iid=?", (J({k: v for k, v in (V or {}).items() if k in ("1", "X", "2", "A1.5", "U1.5", "A2.5", "U2.5")}), int(time.time()), r["iid"])); c.commit()
    I = [r[0] for r in c.execute("SELECT iid FROM m WHERE h IS NULL AND ko < ? AND ko > ?", (now - 6300, now - 172800))]
    if I:
        q = ",".join("?" * len(I))
        for p, s in (("acilis.db", f"SELECT iid, h, a FROM m WHERE h IS NOT NULL AND iid IN ({q})"), ("madenci_sonuc.db", f"SELECT iid, h, a FROM s WHERE h IS NOT NULL AND iid IN ({q})"),
                     ("iddaa_skor.db", f"SELECT iid, ev, dep FROM s WHERE ev IS NOT NULL AND durum='6' AND iid IN ({q})"), ("iddaa_yuzde.db", f"SELECT iid, ev, dep FROM sonuc WHERE ev IS NOT NULL AND iid IN ({q})")):
            try: c.executemany("UPDATE m SET h=?, a=? WHERE iid=?", [(h, a, i) for i, h, a in ro(p).execute(s, I)])
            except Exception: pass
        c.commit()


def karne():
    """Karne: [(başlık, açıklama, [(ad, {n, pct, bek, roi, no})])] — sanal kuponlar (birebir_takip) ve sayfadaki "en çok gelen" sonucun tutması. Kazanç 1 birim, Volkano oranı, %12 vergi düşülmüş"""
    def oz(L):                                                                 # L: (tuttu mu, beklenen ihtimal ya da None, oran ya da None)
        n = len(L); b = [x[1] for x in L if x[1] is not None]; v = [x for x in L if x[2]]
        return dict(n=n, w=sum(x[0] for x in L), pct=round(100 * sum(x[0] for x in L) / n) if n else None, bek=round(100 * sum(b) / len(b)) if b else None, no=len(v), roi=round(100 * sum((x[2] - 1) * .88 if x[0] else -1 for x in v) / len(v)) if v else None)
    T = []; ek = lambda b, a, S: T.append((b, a, [(ad, oz(L)) for ad, L in S if L])) if any(L for _, L in S) else None
    BO = (("1.50 altı", 0, 1.5), ("1.50 - 1.79", 1.5, 1.8), ("1.80 - 2.19", 1.8, 2.2), ("2.20 ve üstü", 2.2, 999)); BN = (("10-19 maç", 10, 20), ("20-49 maç", 20, 50), ("50 ve üstü", 50, 10 ** 9)); acik = 0
    try:
        k = sqlite3.connect(f"file:{os.path.join(D, 'birebir_takip.db')}?mode=ro", uri=True, timeout=10); k.row_factory = sqlite3.Row
        acik = k.execute("SELECT COUNT(*) FROM kupon WHERE durum='acik'").fetchone()[0]
        Q = [dict(r, w=r["durum"] == "kazandi") for r in k.execute("SELECT k.grup, k.tip, k.oran, k.durum, m.ilk, m.son, m.n, m.bek FROM kupon k JOIN mac m USING (iid) WHERE k.durum IN ('kazandi','kaybetti')")]; k.close()
        u = lambda L: [(x["w"], x["bek"] / x["n"] if x["tip"] == "favori" and x["n"] else None, x["oran"]) for x in L]; I = [x for x in Q if x["grup"] == "iyi"]
        ek("Sanal kuponlar", "Maça 90 dk kala açılır, 1 €. Geçmişi iyi: aynı değişimde favori beklenenden çok kazanmış.", [("Geçmişi iyi, favori", u(I)), ("Geçmişi kötü, favori", u([x for x in Q if x["grup"] == "kotu" and x["tip"] == "favori"])), ("Geçmişi kötü, tersine çifte şans", u([x for x in Q if x["grup"] == "kotu" and x["tip"] == "ters"]))])
        ek("Geçmişi iyi favoriler: Volkano oranı", "", [(ad, u([x for x in I if lo <= x["oran"] < hi])) for ad, lo, hi in BO])
        ek("Geçmişi iyi favoriler: iddaa oranı", "", [("Düştü", u([x for x in I if x["son"] < x["ilk"]])), ("Değişmedi", u([x for x in I if x["son"] == x["ilk"]])), ("Çıktı", u([x for x in I if x["son"] > x["ilk"]]))])
        ek("Geçmişi iyi favoriler: kaç maçlık geçmiş", "", [(ad, u([x for x in I if lo <= x["n"] < hi])) for ad, lo, hi in BN])
    except sqlite3.Error: pass
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10); S = []
    for i, s, g, v, h, a in c.execute("SELECT ilk, son, g, vk, h, a FROM m WHERE h IS NOT NULL"):
        i, s, g, v = json.loads(i), json.loads(s), json.loads(g), json.loads(v or "{}")
        if g["n"] < EN_AZ: continue
        e = max(range(3), key=lambda k: (g["d"][k], g["b"][k])); S.append(dict(t=(("1X2"[e] == ("1" if h > a else "X" if h == a else "2")), g["b"][e] / g["n"], v.get("1X2"[e])), e=e, p=g["d"][e] / g["n"], f=s[e] / i[e] - 1, y=max(abs(s[k] / i[k] - 1) for k in range(3)) >= YUKSEK - 1e-9, n=g["n"]))
    c.close(); q = lambda f: [x["t"] for x in S if f(x)]
    ek("Sayfadaki \"en çok gelen\" sonuç", "Bu sonuca oynansaydı. Oran, maçtan önce görülen son Volkano oranı.", [("Bütün maçlar", q(lambda x: True)), ("Yüksek değişim", q(lambda x: x["y"])), ("Diğerleri", q(lambda x: not x["y"]))])
    ek("En çok gelen: geçmişte yüzde kaç", "", [(ad, q(lambda x, lo=lo, hi=hi: lo <= x["p"] < hi)) for ad, lo, hi in (("%50 altı", 0, .5), ("%50 - 59", .5, .6), ("%60 - 69", .6, .7), ("%70 ve üstü", .7, 9))])
    ek("En çok gelen: hangi sonuç", "", [("1", q(lambda x: x["e"] == 0)), ("X", q(lambda x: x["e"] == 1)), ("2", q(lambda x: x["e"] == 2))])
    ek("En çok gelen: Volkano oranı", "", [(ad, [x["t"] for x in S if x["t"][2] and lo <= x["t"][2] < hi]) for ad, lo, hi in BO])
    ek("En çok gelen: o sonucun oranı", "", [("%10+ düştü", q(lambda x: x["f"] <= -.10 + 1e-9)), ("%0 - 10 düştü", q(lambda x: -.10 + 1e-9 < x["f"] < 0)), ("Değişmedi", q(lambda x: x["f"] == 0)), ("Çıktı", q(lambda x: x["f"] > 0))])
    return {"T": T, "acik": acik}


def sayfa(sekme=None):
    now = time.time(); sekme = sekme if sekme in ("yuksek", "tum", "biten", "karne") else "yuksek"; c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10); c.row_factory = sqlite3.Row
    gun = lambda k: time.strftime("%d.%m", time.gmtime(k + 10800))

    def satir(r):
        i, s, g, v = json.loads(r["ilk"]), json.loads(r["son"]), json.loads(r["g"]), json.loads(r["vk"] or "{}"); f = [s[k] / i[k] - 1 for k in range(3)]; b = max(range(3), key=lambda k: abs(f[k])); n = g["n"]; dk = (now - r["t"]) / 60
        x = {"saat": time.strftime("%H:%M", time.gmtime(r["ko"] + 10800)), "gun": "" if gun(r["ko"]) == gun(now) else gun(r["ko"]), "ev": r["ev"], "dep": r["dep"], "ilk": i, "son": s, "f": [round(100 * z) for z in f], "buyuk": abs(f[b]) >= YUKSEK - 1e-9, "b": b, "g": g, "vk": v,
             "az": n < EN_AZ, "kalan": int((r["ko"] - now) / 60), "deg": ("az önce" if dk < 2 else f"{dk:.0f} dk önce" if dk < 60 else f"{dk / 60:.0f} saat önce") if r["nd"] else "", "nd": r["nd"], "skor": f"{r['h']}-{r['a']}" if r["h"] is not None else ""}
        if n:
            d = g["d"]; e = max(range(3), key=lambda k: (d[k], g["b"][k])); x.update(e="1X2"[e], en=d[e], pct=round(100 * d[e] / n), bek=round(100 * g["b"][e] / n), yok=["1X2"[k] for k in range(3) if not d[k]] if n >= EN_AZ else [], yer="1X2"[g["y"]])
            if r["h"] is not None: x["bildi"] = "1X2"[e] == ("1" if r["h"] > r["a"] else "X" if r["h"] == r["a"] else "2")
        return x
    A = [satir(r) for r in c.execute("SELECT * FROM m WHERE ko > ? ORDER BY ko, ev", (now,))]; B = [satir(r) for r in c.execute("SELECT * FROM m WHERE h IS NOT NULL AND ko > ? ORDER BY ko DESC", (now - 172800,))]; Y = sorted((x for x in A if x["buyuk"]), key=lambda x: -abs(x["f"][x["b"]]))
    K = [x for x in B if not x["az"]]; KY = [x for x in K if x["buyuk"]]; o = lambda L: (sum(x["bildi"] for x in L), len(L))
    return {"sekme": sekme, "kr": karne() if sekme == "karne" else None, "L": {"yuksek": Y, "tum": A, "biten": B, "karne": []}[sekme], "ny": len(Y), "nt": len(A), "nb": len(B), "ob": o(K), "oy": o(KY), "yas": int((now - max([os.path.getmtime(p) for p in (DB, DB + "-wal") if os.path.exists(p)])) / 60)}


def rapor():
    for s in ("yuksek", "tum"):
        d = sayfa(s); print(f"\n== {s}: {len(d['L'])}")
        for x in d["L"][:12]: print(x["saat"], x["ev"], "-", x["dep"], x["ilk"], "->", x["son"], x["f"], f"| {x['g']['n']} maç {x['g'].get('d', '')} beklenen {x['g'].get('b', '')}", "| Volkano", x["vk"] or "yok")


def calis():
    c = db()
    while True:
        t0 = time.time()
        try: tur(c)
        except Exception: traceback.print_exc()
        time.sleep(max(5, TUR - (time.time() - t0)))


if __name__ == "__main__": {"calis": calis, "rapor": rapor}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
