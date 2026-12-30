"""AÇILIŞ ORANLARI (30.12 kullanıcı isteği) — SANAL tekli kuponlar, gerçek bahis yok.
BİREBİR açılış: maçın iddaa açılışındaki 1, X ve 2 oranının her biri için, geçmişte o oranı virgülüne kadar AYNI açılmış maçlar (en az 20; yakın oran sayılmaz).
  ANA : bu üç gruptan birinde ≥%88 tutan HER seçenek (1, X, 2, 1X, X2, 12, 1.5 Üst, 2.5 Üst, 2.5 Alt, 3.5 Alt) -> Volkano oranıyla ayrı tekli. Aynı seçenek birden çok gruptan çıkarsa tek kupon, tutma oranı en yüksek grup yazılır
  TERS: favorinin açılış oranı birebir aynı olan maçlarda en sık gelen sonuç favori DEĞİLSE -> o sonuç (1 / X / 2) + ayrı kupon olarak favorinin tersine çifte şans (ev favoriyse X2, deplasman favoriyse 1X)
Geçmiş: nowgoal.db'deki iddaa açılışları + skor, saatte bir yenilenir.
Kupon 1 €, iki ayrı kasa 100 €. Maç iddaa bültenine İLK GİRDİĞİ anda seçim bir kez yapılır (sonra değişmez) ve o anki gerçek Volkano oranıyla kupon kesilir.
Volkano maçı/seçeneği henüz açmadıysa 5 dk'da bir bakılır, açtığı an oynanır; başlayana kadar açmazsa oynanmaz.
  python3 acilis_oran.py calis · rapor"""
import json, os, sqlite3, sys, time, traceback
KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK); D = os.path.join(KOK, "data"); DB = os.path.join(D, "acilis_oran_birebir.db")
EN_AZ, ESIK, TUTAR, KASA0, TEKRAR, VERGI = 20, .88, 1.0, 100.0, 300, .12
AD = {"1": "1", "X": "X", "2": "2", "1X": "1X", "X2": "X2", "12": "12", "U1.5": "Üst 1.5", "U2.5": "Üst 2.5", "A2.5": "Alt 2.5", "A3.5": "Alt 3.5"}
PAZAR = {"1": "Maç sonucu", "X": "Maç sonucu", "2": "Maç sonucu", "1X": "Çifte şans", "X2": "Çifte şans", "12": "Çifte şans"}
W = {"1": lambda h, a: h > a, "X": lambda h, a: h == a, "2": lambda h, a: h < a, "1X": lambda h, a: h >= a, "X2": lambda h, a: h <= a, "12": lambda h, a: h != a,
     "U1.5": lambda h, a: h + a > 1, "U2.5": lambda h, a: h + a > 2, "A2.5": lambda h, a: h + a < 3, "A3.5": lambda h, a: h + a < 4}
sa = lambda t, f="%d.%m %H:%M": time.strftime(f, time.gmtime(t + 10800))
ro = lambda p: sqlite3.connect(f"file:{os.path.join(D, p)}?mode=ro", uri=True, timeout=30)


def db():
    c = sqlite3.connect(DB, timeout=30); c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS mac (iid INTEGER PRIMARY KEY, ko INTEGER, ev TEXT, dep TEXT, o1 REAL, ox REAL, o2 REAL, n INTEGER, dag TEXT, secim TEXT, vk TEXT, vk_t INTEGER, durum TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS kupon (id INTEGER PRIMARY KEY AUTOINCREMENT, kasa TEXT, iid INTEGER, sec TEXT, t INTEGER, ko INTEGER, mac TEXT, oran REAL, tutar REAL, tut INTEGER, n INTEGER, yer TEXT,
                 durum TEXT DEFAULT 'acik', h INTEGER, a INTEGER, net REAL, st INTEGER, UNIQUE (kasa, iid, sec))""")
    c.execute("CREATE TABLE IF NOT EXISTS bilgi (k TEXT PRIMARY KEY, v TEXT)")
    return c


GEC = {"t": 0, "L": []}


def gecmis():
    """[(o1, ox, o2, h, a)] — iddaa'nın NowGoal'daki açılışı + maç skoru"""
    if time.time() - GEC["t"] < 3600 and GEC["L"]: return GEC["L"]
    c = ro("nowgoal.db"); kol = {r[1] for r in c.execute("PRAGMA table_info(ng_match)")}; oj = "odds_json" if "odds_json" in kol else "NULL"; L = []
    for o_js, mk, h, a in c.execute(f"SELECT {oj}, market_json, ft_h, ft_a FROM ng_match WHERE ft_h IS NOT NULL AND ft_a IS NOT NULL"):
        try:
            if "iddaa" not in (o_js or "") and "iddaa" not in (mk or ""): continue
            of = json.loads(o_js) if o_js else None
            if not (of and of.get("watch")): of = (json.loads(mk) or {}).get("odds") if mk else None
            o = [float(x) for x in ((of or {}).get("watch") or {})["iddaa"]["o"][:3]]
            if len(o) == 3 and min(o) > 1: L.append((*o, int(h), int(a)))
        except (KeyError, TypeError, ValueError): continue
    GEC.update(t=time.time(), L=L)
    return L


def incele(o, L):
    """-> (en kalabalık grup, {}, [(kasa, seçenek, tutan, maç, hangi oran)])"""
    S, en, nm = {}, [], 0; o = [round(x, 2) for x in o]
    for t in range(3):
        B = [(x[3], x[4]) for x in L if round(x[t], 2) == o[t]]; n = len(B); nm = max(nm, n)
        if n < EN_AZ: continue
        dag = {k: sum(1 for h, a in B if f(h, a)) for k, f in W.items()}
        for k, v in dag.items():
            if v / n >= ESIK and (k not in S or (v / n, n) > (S[k][2] / S[k][3], S[k][3])): S[k] = ("ana", k, v, n, "1X2"[t])
        if t == (0 if o[0] <= o[2] else 2):
            fav = "1X2"[t]; e = max("1X2", key=lambda k: dag[k])
            if e != fav and dag[e] > dag[fav]: 
                dc = "X2" if fav == "1" else "1X"; en = [("ters", e, dag[e], n, fav), ("ters", dc, dag[dc], n, fav)]
    return nm, {}, list(S.values()) + en


def volkano(ev, dep, ko):
    """-> {seçenek: oran} · maç yoksa None"""
    import iyms_kars as IK, oto_tahmin as O
    from datetime import datetime, timezone
    v, fx = IK._vk_fx(); a, b = IK._ing(ev or ""), IK._ing(dep or "")
    m = O.vk_fx_esle(fx, [(ev, dep), (a, b), (IK._U.get(a.lower(), a), IK._U.get(b.lower(), b))], datetime.fromtimestamp(ko, timezone.utc).isoformat())
    i = next((m[k] for k in ("id", "mac_id", "ai", "event_id") if m.get(k)), None) if m else None
    if i is None: return None
    d = v.get("Offer/GetEventMarkets", [("eventIds", i), ("dpId", v.DP_ID)]); e = d[0] if isinstance(d, list) and d else d; R, CS = {}, []; time.sleep(.3)
    for p in (e or {}).get("m", []):
        x = {}
        for q in p.get("b", []):
            try: od = float(q.get("od"))
            except (TypeError, ValueError): continue
            n = str(q.get("n")).strip().upper().replace(" ", "")
            if str(p.get("id")) == "18":
                s = {"OVER": "U", "VIŠE": "U", "VISE": "U", "UNDER": "A", "MANJE": "A"}.get(n)
                try:
                    if s and od > 1: R[f"{s}{float(q.get('bl'))}"] = od
                except (TypeError, ValueError): pass
            elif od > 1: x[n] = od
        if str(p.get("id")) == "1": R.update({k: x[k] for k in "1X2" if k in x})
        elif set(x) == {"1X", "X2", "12"}: CS.append(x)
    if CS and all(k in R for k in "1X2"):          # ilk/ikinci yarı çifte şansı da var: maç sonucu oranlarına en yakın olan maç sonununkidir
        b = {"1X": 1 / (1 / R["1"] + 1 / R["X"]), "X2": 1 / (1 / R["X"] + 1 / R["2"]), "12": 1 / (1 / R["1"] + 1 / R["2"])}
        R.update(min(CS, key=lambda x: sum(abs(x[k] / b[k] - 1) for k in b)))
    return R


def ilk_oran(c, iid):
    for (js,) in c.execute("SELECT js FROM snap WHERE iid=? ORDER BY t", (iid,)):
        for st, _, o in json.loads(js).values():
            if st == 1:
                q = {str(v[0]).upper(): v[1] for v in o.values()}; r = [q.get("1"), q.get("0") or q.get("X"), q.get("2")]
                if all(r) and min(r) > 1: return r
    return None


def tara(c):
    now = int(time.time()); L = gecmis(); y = ro("iddaa_yuzde.db"); ac = 0
    for iid, ev, dep, ko in y.execute("SELECT iid, ev, dep, ko FROM mac WHERE ko > ? ORDER BY ko", (now,)).fetchall():
        r = c.execute("SELECT * FROM mac WHERE iid=?", (iid,)).fetchone()
        if not r or r["durum"] == "bekliyor":
            if r: S = json.loads(r["secim"] or "[]")
            else:
                o = ilk_oran(y, iid)
                if not o: continue
                n, dag, S = incele(o, L)
                c.execute("INSERT INTO mac VALUES (?,?,?,?,?,?,?,?,?,?,NULL,NULL,?)", (iid, ko, ev, dep, *o, n, json.dumps(dag), json.dumps(S), "bekliyor" if S else "yok")); c.commit()
            if not S:
                if r: c.execute("UPDATE mac SET durum='yok' WHERE iid=?", (iid,))
                continue
            if r and r["vk_t"] and now - r["vk_t"] < TEKRAR: continue
            try: V = volkano(ev, dep, ko)
            except Exception as ex: V = None; print("Volkano", type(ex).__name__, str(ex)[:80], flush=True)
            c.execute("UPDATE mac SET vk=?, vk_t=? WHERE iid=?", (json.dumps(V), now, iid)); eksik = 0
            for kasa, s, t, gn, yer in S:
                od = (V or {}).get(s)
                if not od: eksik += 1; continue
                if kasa_durum(c, kasa)["bos"] < TUTAR: continue
                ac += c.execute("INSERT OR IGNORE INTO kupon (kasa, iid, sec, t, ko, mac, oran, tutar, tut, n, yer) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (kasa, iid, s, now, ko, f"{ev}|{dep}", od, TUTAR, t, gn, yer)).rowcount
            if V and not eksik: c.execute("UPDATE mac SET durum='tamam' WHERE iid=?", (iid,))
            c.commit()
    c.execute("INSERT OR REPLACE INTO bilgi VALUES ('gecmis', ?), ('son', ?)", (str(len(L)), str(now))); c.commit()
    return ac


def sonucla(c):
    A = c.execute("SELECT * FROM kupon WHERE durum='acik' AND ko < ?", (int(time.time()) - 6300,)).fetchall()
    if not A: return 0
    SK, I = {}, sorted({r["iid"] for r in A}); q = ",".join("?" * len(I)); k = 0
    for p, s in (("acilis.db", f"SELECT iid, h, a FROM m WHERE h IS NOT NULL AND iid IN ({q})"), ("madenci_sonuc.db", f"SELECT iid, h, a FROM s WHERE h IS NOT NULL AND iid IN ({q})"),
                 ("iddaa_yuzde.db", f"SELECT iid, ev, dep FROM sonuc WHERE ev IS NOT NULL AND iid IN ({q})"), ("iddaa_skor.db", f"SELECT iid, ev, dep FROM s WHERE ev IS NOT NULL AND durum='6' AND iid IN ({q})")):
        try: SK.update({i: (h, a) for i, h, a in ro(p).execute(s, I)})
        except Exception: pass
    for r in A:
        if r["iid"] in SK:
            h, a = SK[r["iid"]]; w = W[r["sec"]](h, a)
            c.execute("UPDATE kupon SET durum=?, h=?, a=?, net=?, st=? WHERE id=?", ("kazandi" if w else "kaybetti", h, a, round(r["tutar"] * (r["oran"] - 1), 2) if w else -r["tutar"], int(time.time()), r["id"])); k += 1
        elif time.time() - r["ko"] > 172800: c.execute("UPDATE kupon SET durum='iade', net=0, st=? WHERE id=?", (int(time.time()), r["id"]))
    c.commit()
    return k


def kasa_durum(c, kasa):
    net = c.execute("SELECT COALESCE(SUM(net),0) FROM kupon WHERE kasa=? AND durum<>'acik'", (kasa,)).fetchone()[0]; ac = c.execute("SELECT COALESCE(SUM(tutar),0), COUNT(*) FROM kupon WHERE kasa=? AND durum='acik'", (kasa,)).fetchone()
    return {"kasa": KASA0 + net, "bos": KASA0 + net - ac[0], "acik": ac[1], "net": net}


def ozet(L):
    n = len(L); w = sum(r["durum"] == "kazandi" for r in L); t = sum(r["tutar"] for r in L) or 1; net = sum(r["net"] for r in L)
    kv = sum(r["net"] * (1 - VERGI) if r["net"] > 0 else r["net"] for r in L)
    return {"n": n, "w": w, "pct": 100 * w / n if n else 0, "net": net, "roi": 100 * net / t if n else 0, "vroi": 100 * kv / t if n else 0, "oran": sum(r["oran"] for r in L) / n if n else 0}


def sayfa(kasa="ana", sekme="aktif"):
    kasa = kasa if kasa in ("ana", "ters") else "ana"; sekme = sekme if sekme in ("aktif", "biten", "sirada", "karne") else "aktif"; c = db(); now = time.time()
    M = {r["iid"]: r for r in c.execute("SELECT * FROM mac")}; K = c.execute("SELECT * FROM kupon WHERE kasa=? ORDER BY ko, id", (kasa,)).fetchall(); bit = [r for r in K if r["durum"] in ("kazandi", "kaybetti")]

    def kart(r):
        m = M.get(r["iid"]); ev, _, dep = r["mac"].partition("|")
        return {"ev": ev, "dep": dep, "saat": sa(r["ko"]), "canli": r["durum"] == "acik" and r["ko"] <= now, "pazar": PAZAR.get(r["sec"], "Toplam gol"), "sec": AD[r["sec"]], "oran": r["oran"], "tutar": r["tutar"],
                "olasi": r["tutar"] * r["oran"], "durum": r["durum"], "skor": f"{r['h']}-{r['a']}" if r["h"] is not None else "", "net": r["net"], "tut": r["tut"], "n": r["n"], "pct": 100 * r["tut"] / r["n"], "bas": 100 / r["oran"],
                "ac": [m["o1"], m["ox"], m["o2"]] if m else None, "yer": r["yer"], "ay": m[{"1": "o1", "X": "ox", "2": "o2"}[r["yer"]]] if m else None, "zaman": sa(r["t"]), "no": f"AO{r['id']:06d}"}
    S = []
    for m in sorted(M.values(), key=lambda z: z["ko"]):
        if m["ko"] <= now or m["durum"] != "bekliyor": continue
        for ks, s, t, gn, yer in json.loads(m["secim"] or "[]"):
            if ks == kasa and not any(k["iid"] == m["iid"] and k["sec"] == s for k in K):
                vk = (json.loads(m["vk"]) if m["vk"] else None); S.append({"ev": m["ev"], "dep": m["dep"], "saat": sa(m["ko"]), "pazar": PAZAR.get(s, "Toplam gol"), "sec": AD[s], "tut": t, "n": gn, "pct": 100 * t / gn, "yer": yer, "ay": m[{"1": "o1", "X": "ox", "2": "o2"}[yer]], "ac": [m["o1"], m["ox"], m["o2"]],
                                                            "not": "Volkano oranına bakılacak" if not m["vk_t"] else ("Volkano maçı henüz açmadı" if vk is None else "Volkano bu seçeneği henüz açmadı") + ", 5 dakikada bir bakılıyor"})
    k = kasa_durum(c, kasa); g = k["net"]; k["vergili"] = KASA0 + (g * (1 - VERGI) if g > 0 else g); o = ozet(bit)
    kar = [dict(ad=AD[s], **ozet([r for r in bit if r["sec"] == s])) for s in AD if any(r["sec"] == s for r in bit)]
    bant = [dict(ad=ad, **ozet(L)) for ad, L in ((f"{a:.2f} – {b:.2f}" if b < 50 else f"{a:.2f} üstü", [r for r in bit if a <= r["oran"] < b]) for a, b in ((1, 1.05), (1.05, 1.1), (1.1, 1.15), (1.15, 1.25), (1.25, 1.5), (1.5, 2.5), (2.5, 4), (4, 99))) if L]
    seri, x = [KASA0], KASA0
    for r in sorted(bit, key=lambda z: (z["st"], z["id"])): x += r["net"]; seri.append(x)
    if len(seri) > 1:
        lo, hi = min(seri), max(seri); hi = hi if hi > lo else lo + 1; ciz = " ".join(f"{300 * i / (len(seri) - 1):.1f},{70 - 60 * (v - lo) / (hi - lo):.1f}" for i, v in enumerate(seri))
    else: ciz = ""
    B = dict(c.execute("SELECT k, v FROM bilgi").fetchall()); son = float(B.get("son") or 0)
    return {"kasa": kasa, "sekme": sekme, "K": k, "O": o, "aktif": [kart(r) for r in K if r["durum"] == "acik"], "biten": [kart(r) for r in reversed(K) if r["durum"] != "acik"][:200], "sirada": S, "kar": kar, "bant": bant, "ciz": ciz,
            "gecmis": B.get("gecmis", "0"), "yas": int((now - son) / 60) if son else None, "gun": sa(now, "%d.%m.%Y"), "hata": None}


def ters_tamamla(c):
    """30.12: çifte şans sonradan eklendi — başlamamış maçlardaki ters seçimlere de ekle"""
    for m in c.execute("SELECT * FROM mac WHERE ko > ? AND secim LIKE '%ters%'", (int(time.time()),)).fetchall():
        S = json.loads(m["secim"]); T = [x for x in S if x[0] == "ters"]
        if len(T) != 1: continue
        yeni = [list(x) for x in incele([m["o1"], m["ox"], m["o2"]], gecmis())[2] if x[0] == "ters" and x[1] in ("1X", "X2")]
        if yeni: c.execute("UPDATE mac SET secim=?, durum='bekliyor', vk_t=NULL WHERE iid=?", (json.dumps(S + yeni), m["iid"]))
    c.commit()


def calis():
    c = db()
    try: ters_tamamla(c)
    except Exception: traceback.print_exc()
    while True:
        try:
            a, s = tara(c), sonucla(c)
            if a or s: print(sa(time.time()), f"yeni kupon {a} · sonuçlanan {s}", flush=True)
        except Exception: traceback.print_exc()
        time.sleep(60)


def rapor():
    c = db()
    for k in ("ana", "ters"):
        d = sayfa(k); o = d["O"]; print(f"{k.upper():5} kasa {d['K']['kasa']:.2f} € · açık {d['K']['acik']} · biten {o['n']} · tuttu %{o['pct']:.0f} · ROI %{o['roi']:+.1f} (vergili %{o['vroi']:+.1f}) · sırada {len(d['sirada'])}")
    print("geçmiş maç", d["gecmis"], "· son tarama", d["yas"], "dk önce · bültende incelenen, kurala uyan", c.execute("SELECT COUNT(*), SUM(durum<>'yok') FROM mac WHERE ko>?", (time.time(),)).fetchone()[0:2])


if __name__ == "__main__": {"calis": calis, "rapor": rapor}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
