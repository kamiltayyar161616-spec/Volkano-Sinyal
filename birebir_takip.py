"""BİREBİR DEĞİŞİM TAKİBİ (31.12, kullanıcı onayı "Kur") — SANAL, gerçek bahis yok, bota ve SAHA sayfalarına dokunmaz.
Maça 90 dk kala bir kez: iddaa ilk oranı -> o anki oranı. Favorinin değişimi virgülüne kadar aynı olan geçmiş maçlar (izlenen bütün bürolar, maç başına 1, en az 10 maç).
  İYİ  : favori o maçlarda oranın beklediğinden fazla (ya da eşit) kazanmış -> 1 € favori
  KÖTÜ : beklenenden az kazanmış -> 1 € favori (karşılaştırma için) + 1 € favorinin tersine çifte şans
Oran gerçek Volkano oranı; Volkano açmadıysa maç başlayana kadar 5 dk'da bir bakılır. Tur 5 dk. Karar: her grupta 100 kupon.
  python3 birebir_takip.py calis · rapor · kur"""
import json, os, sqlite3, subprocess, sys, time, traceback
KOK = os.environ.get("K", "/root/Volkano-Sinyal"); sys.path.insert(0, KOK); D = os.path.join(KOK, "data"); DB = os.path.join(D, "birebir_takip.db")
ONCE, EN_AZ, TUR, VERGI = 5400, 10, 300, .12
ro = lambda p: sqlite3.connect(f"file:{os.path.join(D, p)}?mode=ro", uri=True, timeout=60)
W = {"1": lambda h, a: h > a, "2": lambda h, a: h < a, "1X": lambda h, a: h >= a, "X2": lambda h, a: h <= a}


def db():
    c = sqlite3.connect(DB, timeout=30); c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS mac (iid INTEGER PRIMARY KEY, ko INTEGER, ev TEXT, dep TEXT, t INTEGER, fav TEXT, ilk REAL, son REAL, n INTEGER, d1 INTEGER, dx INTEGER, d2 INTEGER, bek REAL, grup TEXT, vk TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS kupon (iid INTEGER, grup TEXT, tip TEXT, sec TEXT, oran REAL, t INTEGER, durum TEXT DEFAULT 'acik', h INTEGER, a INTEGER, PRIMARY KEY (iid, sec))"); return c


def oranlar(y, iid):
    """iddaa maç sonucu: (ilk, son)"""
    L = []
    for sira in ("ASC", "DESC"):
        o = None
        for (js,) in y.execute(f"SELECT js FROM snap WHERE iid=? ORDER BY t {sira}", (iid,)):
            for st, _, x in json.loads(js).values():
                if st == 1:
                    q = {str(v[0]).upper(): v[1] for v in x.values()}; r = [q.get("1"), q.get("0") or q.get("X"), q.get("2")]
                    if all(r) and min(r) > 1: o = r
            if o: break
        L.append(o)
    return L


def gecmis(ISTE):
    """ISTE: {(yön, ilk, son): {}} doldurur -> {mid: (h, a, favorinin marjsız ihtimali)}"""
    n = ro("nowgoal.db"); kol = {x[1] for x in n.execute("PRAGMA table_info(ng_match)")}; oj = "odds_json" if "odds_json" in kol else "NULL"
    for mid, o_js, mk, h, a in n.execute(f"SELECT mid, {oj}, market_json, ft_h, ft_a FROM ng_match WHERE ft_h IS NOT NULL AND ft_a IS NOT NULL"):
        try:
            of = json.loads(o_js) if o_js else None
            if not (of and of.get("watch")): of = (json.loads(mk) or {}).get("odds") if mk else None
            for x in ((of or {}).get("watch") or {}).values():
                o, q = x.get("o"), x.get("c")
                if not o or not q or not all(q[:3]): continue
                for t in (0, 2):
                    G = ISTE.get((t, round(float(o[t]), 2), round(float(q[t]), 2))) if o[t] else None
                    if G is not None and mid not in G: G[mid] = (h, a, (1 / float(q[t])) / sum(1 / float(v) for v in q[:3]))
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError): continue


def tur(c):
    from acilis_oran import volkano
    now = int(time.time()); y = ro("iddaa_yuzde.db"); var = {r[0] for r in c.execute("SELECT iid FROM mac")}; Y, ISTE = [], {}
    for iid, ev, dep, ko in y.execute("SELECT iid, ev, dep, ko FROM mac WHERE ko > ? AND ko <= ?", (now, now + ONCE)).fetchall():
        if iid in var: continue
        i, s = oranlar(y, iid)
        if not i or not s: continue
        t = 0 if s[0] <= s[2] else 2; k = (t, round(i[t], 2), round(s[t], 2)); ISTE[k] = {}; Y.append((iid, ko, ev, dep, k))
    if Y: gecmis(ISTE)
    for iid, ko, ev, dep, k in Y:
        G = list(ISTE[k].values()); n = len(G); d = [sum(h > a for h, a, _ in G), sum(h == a for h, a, _ in G), sum(h < a for h, a, _ in G)]; b = sum(z[2] for z in G)
        g = "az" if n < EN_AZ else "iyi" if d[k[0]] >= b else "kotu"
        c.execute("INSERT OR IGNORE INTO mac VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)", (iid, ko, ev, dep, now, "1X2"[k[0]], k[1], k[2], n, *d, round(b, 2), g)); c.commit()
        print(time.strftime("%d.%m %H:%M", time.gmtime(now + 10800)), ev, "-", dep, f"{'1X2'[k[0]]} {k[1]:.2f}->{k[2]:.2f}", f"{n} maç {d} beklenen {b:.1f}", g, flush=True)
    for m in c.execute("SELECT * FROM mac WHERE grup IN ('iyi','kotu') AND ko > ?", (now,)).fetchall():
        S = [("favori", m["fav"])] + ([("ters", "X2" if m["fav"] == "1" else "1X")] if m["grup"] == "kotu" else []); var = {r[0] for r in c.execute("SELECT sec FROM kupon WHERE iid=?", (m["iid"],))}
        S = [x for x in S if x[1] not in var]
        if not S: continue
        try: V = volkano(m["ev"], m["dep"], m["ko"])
        except Exception as ex: V = None; print("Volkano", type(ex).__name__, str(ex)[:80], flush=True)
        for tip, s in S:
            if (V or {}).get(s): c.execute("INSERT OR IGNORE INTO kupon (iid, grup, tip, sec, oran, t) VALUES (?,?,?,?,?,?)", (m["iid"], m["grup"], tip, s, V[s], now))
        c.commit()
    A = c.execute("SELECT k.iid, k.sec, m.ko FROM kupon k JOIN mac m USING (iid) WHERE k.durum='acik' AND m.ko < ?", (now - 6300,)).fetchall()
    if A:
        I = sorted({r["iid"] for r in A}); q = ",".join("?" * len(I)); SK = {}
        for p, s in (("acilis.db", f"SELECT iid, h, a FROM m WHERE h IS NOT NULL AND iid IN ({q})"), ("madenci_sonuc.db", f"SELECT iid, h, a FROM s WHERE h IS NOT NULL AND iid IN ({q})"),
                     ("iddaa_yuzde.db", f"SELECT iid, ev, dep FROM sonuc WHERE ev IS NOT NULL AND iid IN ({q})"), ("iddaa_skor.db", f"SELECT iid, ev, dep FROM s WHERE ev IS NOT NULL AND durum='6' AND iid IN ({q})")):
            try: SK.update({i: (h, a) for i, h, a in ro(p).execute(s, I)})
            except Exception: pass
        for r in A:
            if r["iid"] in SK: h, a = SK[r["iid"]]; c.execute("UPDATE kupon SET durum=?, h=?, a=? WHERE iid=? AND sec=?", ("kazandi" if W[r["sec"]](h, a) else "kaybetti", h, a, r["iid"], r["sec"]))
            elif now - r["ko"] > 172800: c.execute("UPDATE kupon SET durum='iade' WHERE iid=? AND sec=?", (r["iid"], r["sec"]))
        c.commit()


def rapor():
    c = db(); g = dict(c.execute("SELECT grup, COUNT(*) FROM mac GROUP BY 1").fetchall()); print(f"bakılan maç {sum(g.values())} · iyi {g.get('iyi', 0)} · kötü {g.get('kotu', 0)} · geçmişi az {g.get('az', 0)}")
    print(f"{'kupon':32}{'açık':>5}{'biten':>6}{'tuttu':>7}{'ort.oran':>9}{'gereken':>8}{'net €':>8}{'vergili ROI':>12}")
    for gr, tip, ad in (("iyi", "favori", "İYİ geçmiş · favori"), ("kotu", "favori", "KÖTÜ geçmiş · favori"), ("kotu", "ters", "KÖTÜ geçmiş · tersi çifte şans")):
        R = c.execute("SELECT oran, durum FROM kupon WHERE grup=? AND tip=?", (gr, tip)).fetchall(); B = [r for r in R if r["durum"] in ("kazandi", "kaybetti")]; n = len(B); z = f"{ad:32}{sum(r['durum'] == 'acik' for r in R):>5}{n:>6}"
        if n:
            w = [r["durum"] == "kazandi" for r in B]; o = sum(r["oran"] for r in B) / n; net = sum((r["oran"] - 1) * (1 - VERGI) if k else -1 for r, k in zip(B, w)); z += f"{100 * sum(w) / n:>6.0f}%{o:>9.2f}{100 / (1 + (o - 1) * (1 - VERGI)):>7.0f}%{net:>+8.2f}{100 * net / n:>+11.1f}%"
        print(z)
    for r in c.execute("SELECT m.ko, m.ev, m.dep, m.fav, m.ilk, m.son, m.n, m.d1, m.dx, m.d2, m.bek, m.grup, group_concat(k.sec || ' @' || k.oran || ' ' || k.durum, ' · ') s, MAX(k.h) h, MAX(k.a) a FROM mac m LEFT JOIN kupon k USING (iid) WHERE m.grup <> 'az' GROUP BY m.iid ORDER BY m.ko DESC LIMIT 15"):
        print(time.strftime("%d.%m %H:%M", time.gmtime(r["ko"] + 10800)), f"{r['ev']} - {r['dep']}", f"{r['fav']} {r['ilk']:.2f}->{r['son']:.2f} · {r['n']} maç {r['d1']}/{r['dx']}/{r['d2']} (favori beklenen {r['bek']:.0f}) {'İYİ' if r['grup'] == 'iyi' else 'KÖTÜ'} | {r['s'] or 'Volkano açmadı'}" + (f" | {r['h']}-{r['a']}" if r["h"] is not None else ""))


def calis():
    c = db()
    while True:
        try: tur(c)
        except Exception: traceback.print_exc()
        time.sleep(TUR)


def kur():
    sh = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout.strip()
    open("/etc/systemd/system/birebir-takip.service", "w").write(f"[Unit]\nDescription=Birebir degisim takibi - sanal kayit\nAfter=network-online.target\n\n[Service]\nWorkingDirectory={KOK}\nExecStart=/usr/bin/python3 -u birebir_takip.py calis\nRestart=always\nRestartSec=20\nNice=10\n\n[Install]\nWantedBy=multi-user.target\n")
    sh("systemctl", "daemon-reload"); sh("systemctl", "enable", "birebir-takip"); sh("systemctl", "restart", "birebir-takip"); print("ilk tur bekleniyor (60 sn)...", flush=True); time.sleep(60)
    J = sh("journalctl", "-u", "birebir-takip", "--since", "-70s", "--no-pager", "-o", "cat"); print(J[-700:]); d = sh("systemctl", "is-active", "birebir-takip"); rapor(); print("TAMAM" if d == "active" and "Traceback" not in J else "SORUN VAR, çıktıyı at")


if __name__ == "__main__": {"calis": calis, "rapor": rapor, "kur": kur}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
