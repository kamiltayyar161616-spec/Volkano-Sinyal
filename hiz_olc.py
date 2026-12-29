"""30.12 HIZ ÖLÇÜMÜ (SADECE OKUR, bahis yok, bota dokunmaz). Kullanıcı: "golleri kaçırıyor, en hızlı kaynaktan çekelim".
Aynı golü kim kaç saniye önce gösteriyor + Volkano golden kaç sn önce kilitleniyor + iddaa oranı düştüğü an Volkano açık mı?
Kaynaklar: volkano (site soketi, anlık) · iddaa_soket (anlık) · iddaa_liste (4 sn) · 1xbet (4 sn) · flashscore (5 sn) · 7m (10 sn)
Ölçüm tanımları: 'iddaa düştü' = skorun hemen üstündeki Üst çizgisinin oranı son 30 sn'deki en yüksek değerinden ≥%15 düşük.
  python3 hiz_olc.py calis  ·  python3 hiz_olc.py rapor      kayıt: data/hiz_olc.db"""
import json, os, sqlite3, sys, threading, time, traceback, urllib.request
from bisect import bisect_right
from collections import defaultdict, deque
from statistics import median
KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
DB = os.path.join(KOK, "data", "hiz_olc.db")
FS = "https://global.flashscore.ninja/2/x/feed/f_1_0_3_en_1"
SB = "wss://sportsbooksocket.iddaa.com/"
KIL = threading.Lock(); EV = {}; ESLE = {}; SK = defaultdict(dict); SBM = {}; YAZ = deque(); SAY = defaultdict(int); HATA = {}
UB = None


def log(*a): print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS gol (iid INTEGER, top INTEGER, src TEXT, t REAL, mac TEXT, PRIMARY KEY (iid, top, src))")
    c.execute("CREATE TABLE IF NOT EXISTS durum (iid INTEGER, kim TEXT, t REAL, acik INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS dus (iid INTEGER, top INTEGER, t REAL, o0 REAL, o1 REAL, PRIMARY KEY (iid, top))")
    return c


def bul(src, sid, ev, dep):
    k = (src, sid); v = ESLE.get(k)
    if v is not None and (v[0] or time.time() - v[1] < 60): return v[0]
    i = UB._bul(ev, dep, [(x["ev"], x["dep"], j) for j, x in list(EV.items())])
    ESLE[k] = (i, time.time()); return i


def gor(src, iid, top, t):
    """kaynak src, iid maçında toplam golü top gösterdi"""
    if iid is None: return
    p = SK[src].get(iid); SK[src][iid] = top
    if p is not None and top == p + 1:
        YAZ.append(("INSERT OR IGNORE INTO gol VALUES (?,?,?,?,?)", (iid, top, src, t, f"{EV[iid]['ev']} - {EV[iid]['dep']}" if iid in EV else "")))


def t_iddaa(B):
    for e in B._get(B.IDDAA_URL)["data"]["events"]:
        if e.get("sid") != 1 or not e.get("il"): continue
        P = {}
        for m in e.get("m") or []:
            if m.get("st") == 14 and m.get("sov"):
                L = [str(o.get("n")) for o in m.get("o") or []]
                if "Üst" in L: P[float(str(m["sov"]).replace(",", "."))] = (m.get("i"), L.index("Üst") + 1, m["o"][L.index("Üst")].get("odd"), m.get("s"))
        x = EV.setdefault(e["i"], {}); x.update(ev=e.get("hn") or "", dep=e.get("an") or "", P=P, son=time.time())
        sc = e.get("sc") or {}
        try: gor("iddaa_liste", e["i"], int(sc["ht"]["c"]) + int(sc["at"]["c"]), time.time())
        except (KeyError, TypeError, ValueError): pass
    for i in [i for i, x in list(EV.items()) if time.time() - x["son"] > 900]: EV.pop(i, None)
    SAY["iddaa"] = len(EV)


def t_xb(B):
    L = B.xbet(); SAY["1xbet"] = len(L)
    for I, x in L.items(): gor("1xbet", bul("1xbet", I, x["ev"] or "", x["dep"] or ""), x["s1"] + x["s2"], time.time())


def t_fs(B):
    with urllib.request.urlopen(urllib.request.Request(FS, headers=UB.FS_H), timeout=15) as f: s = f.read().decode("utf-8", "replace")
    x, n, t = {}, 0, time.time()
    for p in s.split("¬") + ["~AA÷"]:
        k, _, v = p.partition("÷")
        if k == "~AA":
            if x.get("AB") == "2" and x.get("AE") and x.get("AF"):
                try: gor("flashscore", bul("flashscore", x["id"], x["AE"], x["AF"]), int(x["AG"]) + int(x["AH"]), t); n += 1
                except (KeyError, ValueError): pass
            x = {"id": v}
        elif k in ("AB", "AE", "AF", "AG", "AH"): x[k] = v
    SAY["flashscore"] = n


def t_7m(B):
    import m7
    P = m7.program(); t = time.time(); c = m7._db(); n = yeni = 0
    for i, m in P.items():
        if m["durum"] not in (1, 2, 3): continue
        r = c.execute("SELECT ta, tb FROM ad WHERE id=?", (i,)).fetchone()
        if not r and yeni < 10:
            yeni += 1
            try: r = m7.ad(i, c)
            except Exception: r = None
        if r and r[0]: gor("7m", bul("7m", i, r[0], r[1]), m["ev"] + m["dep"], t); n += 1
    c.close(); SAY["7m"] = n


VF = {}
def t_vfix(B):
    F = B.volkano_fix()
    if F: VF.clear(); VF.update(F)
    SAY["volkano"] = len(VF)


def soket(hub):
    import websocket
    while True:
        w = None
        try:
            w = websocket.create_connection(SB + hub, timeout=30, header=["User-Agent: Mozilla/5.0", "Origin: https://www.iddaa.com"])
            w.send('{"protocol":"json","version":1}\x1e')
            while True:
                raw = w.recv(); t = time.time()
                if not raw: raise ConnectionError("kapandı")
                for p in raw.split("\x1e"):
                    if not p: continue
                    m = json.loads(p)
                    if m.get("type") == 6: w.send('{"type":6}\x1e'); continue
                    if m.get("type") == 7: raise ConnectionError("sunucu kapattı")
                    if m.get("type") != 1: continue
                    SAY["soket_mesaj"] += 1
                    for a in m.get("arguments") or []:
                        if isinstance(a, str): a = json.loads(a)
                        if not isinstance(a, dict) or a.get("sid") != 1: continue
                        if m.get("target") == "currentScore":
                            try: gor("iddaa_soket", a["id"], int(a["ht"]["c"]) + int(a["at"]["c"]), t)
                            except (KeyError, TypeError, ValueError): pass
                            continue
                        for x in a.get("m") or []:
                            if x.get("i") is None: continue
                            S = SBM.setdefault(x["i"], {"s": None, "o": {}})
                            if "s" in x: S["s"] = x["s"]
                            for o in x.get("o") or []:
                                if o.get("n") is not None and "o" in o: S["o"][str(o["n"])] = o["o"]
        except Exception as e:
            HATA["soket " + hub] = repr(e)[:80]
        finally:
            try: w and w.close()
            except Exception: pass
        time.sleep(3)


DUR = {}; GEC = defaultdict(deque)
def durum(kim, iid, acik, t):
    if DUR.get((kim, iid)) != acik:
        DUR[(kim, iid)] = acik; YAZ.append(("INSERT INTO durum VALUES (?,?,?,?)", (iid, kim, t, acik)))


def izle(VS):
    """0.5 sn'de bir: Volkano skor + kilit (bellekten), iddaa Üst oranı düşüşü (bellekten)"""
    while True:
        try:
            t = time.time(); bagli = VS._d.get("durum") == "bağlandı" and VS._d.get("son_mesaj") and t - VS._d["son_mesaj"] < 90
            SAY["volkano_bagli"] = int(bool(bagli))
            if bagli:
                with VS._lock:
                    S = {a: (x["h"], x["a"]) for a, x in VS.SKOR.items() if a in VF}
                    O = {a: int(any(k[0] == "18" and k[1] == "over" and v[1] == "O" for k, v in x["b"].items())) for a, x in VS.ORAN.items() if a in VF and any(k[0] == "18" for k in x["b"])}
                for a, f in list(VF.items()):
                    if a not in S and a not in O: continue
                    iid = bul("volkano", a, f["ev"], f["dep"])
                    if iid is None: continue
                    if a in S and None not in S[a]: gor("volkano", iid, sum(S[a]), t)
                    if a in O: durum("volkano", iid, O[a], t)
            for iid, x in list(EV.items()):
                top = SK["iddaa_soket"].get(iid, SK["iddaa_liste"].get(iid))
                m = (x.get("P") or {}).get((top or 0) + .5) if top is not None else None
                if not m: continue
                s = SBM.get(m[0]) or {}; od = s.get("o", {}).get(str(m[1])) or m[2]; acik = int((s.get("s") if s.get("s") is not None else m[3]) == 1)
                durum("iddaa", iid, acik, t)
                if not acik or not od: continue
                q = GEC[(iid, top)]; q.append((t, float(od)))
                while q and t - q[0][0] > 30: q.popleft()
                mx = max(o for _, o in q)
                if float(od) <= .85 * mx: YAZ.append(("INSERT OR IGNORE INTO dus VALUES (?,?,?,?,?)", (iid, top, t, mx, float(od))))
        except Exception as e:
            HATA["izle"] = repr(e)[:100]
        time.sleep(.5)


def dongu(ad, f, ara, B):
    while True:
        t = time.time(); bek = ara
        try: f(B); HATA.pop(ad, None)
        except Exception as e: HATA[ad] = repr(e)[:80]; bek = 30
        time.sleep(max(1, bek - (time.time() - t)))


def calis():
    global UB
    import bingo as B, uzlasi_basket as U, vk_canli_skor as VS
    UB = U; c = db(); VS.start_background()
    for ad, f, ara in (("iddaa", t_iddaa, 4), ("1xbet", t_xb, 4), ("flashscore", t_fs, 5), ("7m", t_7m, 10), ("volkano", t_vfix, 60)):
        threading.Thread(target=dongu, args=(ad, f, ara, B), daemon=True).start()
    for h in ("sportsBookHubLite", "sportsBookHub"): threading.Thread(target=soket, args=(h,), daemon=True).start()
    threading.Thread(target=izle, args=(VS,), daemon=True).start()
    log("başladı (sadece ölçüm)"); son = 0
    while True:
        time.sleep(2)
        while YAZ:
            q, a = YAZ.popleft()
            c.execute(q, a)
        c.commit()
        if time.time() - son > 300 or (son == 0 and SAY["volkano_bagli"]):
            son = time.time(); log("maç", dict(SAY), "· gol kaydı", c.execute("SELECT COUNT(*) FROM gol").fetchone()[0], "· hata", HATA or "yok")


def rapor(k=os.path.join(KOK, "data")):
    c = sqlite3.connect(f"file:{os.path.join(k, 'hiz_olc.db')}?mode=ro", uri=True)
    G = defaultdict(dict)
    for i, top, s, t in c.execute("SELECT iid, top, src, t FROM gol"): G[(i, top)][s] = t
    G = {q: v for q, v in G.items() if "volkano" in v}
    print(f"Volkano'da görülen gol {len(G)}\n\n1) AYNI GOLÜ VOLKANO'DAN KAÇ SN SONRA (+) / ÖNCE (−) GÖSTERİYOR")
    for s in ("iddaa_soket", "iddaa_liste", "1xbet", "flashscore", "7m"):
        D = sorted(v[s] - v["volkano"] for v in G.values() if s in v and abs(v[s] - v["volkano"]) < 600)
        if D: print(f"   {s:12} {len(D):4} gol · ortanca {median(D):+6.1f} sn · Volkano'dan önce %{100*sum(d < 0 for d in D)/len(D):.0f}")
    H = defaultdict(list)
    for i, kim, t, a in c.execute("SELECT iid, kim, t, acik FROM durum ORDER BY t"): H[(kim, i)].append((t, a))

    def kilit(i, t):
        """t anından önceki son kesintisiz Volkano kilidinin başlangıcı"""
        L = H.get(("volkano", i), []); j = bisect_right([z[0] for z in L], t) - 1
        return L[j][0] if j >= 0 and L[j][1] == 0 else None

    KL = {q: kilit(q[0], v["volkano"] + 1) for q, v in G.items()}
    D = sorted(G[q]["volkano"] - x for q, x in KL.items() if x)
    if D: print(f"\n2) VOLKANO GOL YAZILMADAN KAÇ SN ÖNCE KİLİTLENİYOR: {len(D)} gol · ortanca {median(D):.0f} sn (en az {D[0]:.0f}, en çok {D[-1]:.0f})")
    X = {(i, top): t for i, top, t in c.execute("SELECT iid, top, t FROM dus")}; W = []; dg = 0
    for (i, top), v in G.items():
        t = X.get((i, top - 1))
        if t is None or not -30 <= v["volkano"] - t <= 180: continue
        dg += 1; kb = KL[(i, top)]
        W.append((kb - t) if kb else (v["volkano"] - t))
    print(f"\n3) iddaa ORANI GOLDEN ÖNCE DÜŞTÜ: {dg} gol. O an Volkano hâlâ açıksa kaç sn vardı?")
    if W:
        for s in (0, 3, 5, 10, 20): print(f"   en az {s:2} sn açık: {sum(w > s for w in W):3} / {len(W)}  (%{100*sum(w > s for w in W)/len(W):.0f})")
    bos = [q for q in X if not (G.get((q[0], q[1] + 1)) and -30 <= G[(q[0], q[1] + 1)]["volkano"] - X[q] <= 180)]
    print(f"   iddaa düştü ama 3 dk içinde gol GELMEDİ: {len(bos)}")
    print("\n4) BUGÜNKÜ SİNYALLER GELDİĞİNDE VOLKANO AÇIK MIYDI")
    for ad, dosya, sql in (("Ucuz A/Ü", "ucuz_bot.db", "SELECT iid, MIN(t) FROM iz WHERE t > ? GROUP BY iid, g1, g2"), ("İddaa Sinyal", "iddaa_sinyal.db", "SELECT iid, COALESCE(t_ek, t) FROM s WHERE tip='ana' AND t > ?")):
        bas = min((z[0] for L in H.values() for z in L), default=time.time()); n = a = 0
        for i, t in sqlite3.connect(f"file:{os.path.join(k, dosya)}?mode=ro", uri=True).execute(sql, (bas,)):
            L = H.get(("volkano", i), []); j = bisect_right([z[0] for z in L], t) - 1
            if j >= 0: n += 1; a += L[j][1]
        print(f"   {ad:13} {n} sinyal · Volkano açık {a}" + (f" (%{100*a/n:.0f})" if n else ""))


if __name__ == "__main__":
    {"calis": calis, "rapor": rapor}[sys.argv[1] if len(sys.argv) > 1 else "rapor"](*sys.argv[2:])
