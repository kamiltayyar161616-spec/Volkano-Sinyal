"""VOLKANO KAFES (30.12 kullanıcı: "bakış açımızı değiştiriyoruz, Volkano kafes olacak"). SADECE KAYIT, bahis yok.
Kaynak Volkano (canlı akış, vk_akis.py), oynanacak yer iddaa. Sinyal kuralı Ucuz A/Ü ile AYNI:
  Volkano Üst oranı × Pinnacle ihtimali <= 0.50 -> ucuz çizgi · güç = aynı maç+skorda 120 sn içindeki farklı ucuz Üst çizgisi sayısı (1 / 2 / 3+)
Her güç seviyesine ilk ulaşıldığında iddaa ve Volkano'nun +0.5 / +1.5 Üst oranı: 0, 2, 5, 10, 30 sn sonra.
Ayarlar (kullanıcıya söylendi): Pinnacle (7M) maç başına 60 sn'de bir. Tarama 2 sn · 88' sonrası sinyal yok (Ucuz ile aynı) · Pinnacle kaydı en çok 10 dk eski, aynı skor.
  python3 vk_kafes.py calis · rapor"""
import os, sqlite3, sys, threading, time, traceback
from collections import defaultdict, deque
from statistics import mean, median
KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
D = os.path.join(KOK, "data"); DB = os.path.join(D, "vk_kafes.db")
ESIK, PENCERE, OFS, PIN_SN, TUR, DK_MAX, PIN_YAS = 0.50, 120, (0, 2, 5, 10, 30), 60, 2, 88, 600
MAC, PIN, YAZ, SAY = {}, {}, deque(), defaultdict(int)       # ai -> {iid, mac, dk, mid, ko} · mid -> (t, satır listesi)
_kl = threading.Lock()


def log(*a): print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS iz (ai TEXT, g INTEGER, cz REAL, t REAL, iid INTEGER, mac TEXT, dk REAL, skor TEXT, oran REAL, adil REAL, r REAL, pin_yas REAL, PRIMARY KEY (ai, g, cz))")
    c.execute("CREATE TABLE IF NOT EXISTS s (ai TEXT, g INTEGER, guc INTEGER, t REAL, iid INTEGER, mac TEXT, dk REAL, skor TEXT, PRIMARY KEY (ai, g, guc))")
    c.execute("CREATE TABLE IF NOT EXISTS o (ai TEXT, g INTEGER, guc INTEGER, ofs INTEGER, i05 REAL, i15 REAL, v05 REAL, v15 REAL, gecikme REAL, PRIMARY KEY (ai, g, guc, ofs))")
    c.execute("CREATE TABLE IF NOT EXISTS gol (ai TEXT, top INTEGER, t REAL, PRIMARY KEY (ai, top))")
    c.execute("CREATE TABLE IF NOT EXISTS mac (ai TEXT PRIMARY KEY, iid INTEGER, mac TEXT, ko REAL, top INTEGER, son REAL, bitti INTEGER DEFAULT 0)")
    return c


def esle_dongu(U, B):
    """15 sn'de bir: Volkano canlı futbol <-> iddaa (Betradar no) <-> 7M Pinnacle maç no"""
    import iyms_kars as IK
    while True:
        try:
            v, _ = IK._vk_fx(); U.program()
            F = (v.get("Offer/GetFixtures", [("sportId", 1), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
            E = {str(e.get("bri")): e for e in B._get(B.IDDAA_URL)["data"]["events"] if e.get("sid") == 1 and e.get("il") and e.get("bri")}
            Y = {}; SAY["volkano"] = 0
            for f in F:
                if str(f.get("si")) != "1" or f.get("s") != "InProgress":
                    continue
                SAY["volkano"] += 1
                e = next((E[str(x["ed"])] for x in f.get("v") or [] if str(x.get("pn")).lower() == "betradar" and str(x.get("ed")) in E), None)
                if not e:
                    continue
                try: dk = float((e.get("sc") or {}).get("min") or 0)
                except (TypeError, ValueError): dk = 0.0
                ko = float(e.get("d") or 0); ko = ko / 1000 if ko > 1e12 else ko
                Y[f["ai"]] = {"iid": e["i"], "mac": f"{e.get('hn')} - {e.get('an')}", "dk": dk, "mid": U.esles(e), "ko": ko}
            with _kl:
                MAC.clear(); MAC.update(Y)
            SAY["iddaa"], SAY["pinnacle"] = len(Y), sum(1 for x in Y.values() if x["mid"])
        except Exception:
            traceback.print_exc()
        time.sleep(15)


def pin_dongu(U):
    while True:
        with _kl:
            M = [x["mid"] for x in MAC.values() if x["mid"]]
        for mid in M:
            if time.time() - PIN.get(mid, (0,))[0] < PIN_SN:
                continue
            try: PIN[mid] = (time.time(), U.pin_ou(mid))
            except Exception as e: SAY["pin_hata"] += 1; PIN[mid] = (time.time(), [])
            time.sleep(0.3)
        for k in [k for k in list(PIN) if k not in M]: PIN.pop(k, None)
        time.sleep(1)


def ucuzlar(U, C, g, L):
    """C: vk_akis.cizgiler · L: Pinnacle satırları -> [(çizgi, oran, adil, r, pin yaşı)]"""
    R = [o for o in L if o[4] + o[5] == g and time.time() - o[0] <= PIN_YAS]
    if not R:
        return None
    o = R[-1]; lam = U.PC._lam(o[1], g, o[2], o[3]); out = []
    for cz, x in C.items():
        if cz <= g or cz % 1 != .5 or "over" not in x or x["over"][1] != "O" or not x["over"][0]:
            continue
        p = 1 / U.PC._ust_adil(cz, g, lam); r = x["over"][0] * p
        if .02 <= p <= .98 and r <= ESIK:
            out.append((cz, x["over"][0], round(1 / p, 2), round(r, 3), round(time.time() - o[0])))
    return out


def olc(U, A, ai, g, guc, iid, t0):
    """OFS anlarında iki tarafın +0.5 / +1.5 Üst oranı"""
    for of in OFS:
        time.sleep(max(0, t0 + of - time.time())); t = time.time()
        try: I = U.iddaa_cizgiler(iid)
        except Exception: I = {}
        C = A.cizgiler(ai) or {}
        v = lambda ek: next((x["over"][0] for x in [C.get(g + ek) or {}] if "over" in x and x["over"][1] == "O"), None)
        i = lambda ek: (I.get(g + ek) or (None,))[0]
        YAZ.append(("INSERT OR IGNORE INTO o VALUES (?,?,?,?,?,?,?,?,?)", (ai, g, guc, of, i(.5), i(1.5), v(.5), v(1.5), round(t - t0 - of, 1))))


def calis():
    import bingo as B, ucuz_bot as U, vk_akis as A, vk_canli_skor as VS
    eksik = [f for f in ("pin_ou", "program", "esles", "iddaa_cizgiler", "PC") if not hasattr(U, f)]
    if eksik: sys.exit(f"ucuz_bot'ta yok: {eksik}")
    c = db(); A.basla(); VS.start_background()
    threading.Thread(target=esle_dongu, args=(U, B), daemon=True).start(); threading.Thread(target=pin_dongu, args=(U,), daemon=True).start()
    log("başladı (sadece kayıt, bahis yok)"); son, SK, IZ = 0, {}, defaultdict(dict)
    while True:
        time.sleep(TUR); now = time.time(); bak = 0
        try:
            with _kl: M = dict(MAC)
            for ai, x in M.items():
                s = VS.skor(ai)
                if not s: continue
                g, sk = s[0] + s[1], f"{s[0]}-{s[1]}"
                if ai in SK and g == SK[ai] + 1: YAZ.append(("INSERT OR IGNORE INTO gol VALUES (?,?,?)", (ai, g, now)))
                SK[ai] = g
                if not x["mid"] or x["dk"] > DK_MAX: continue
                C, P = A.cizgiler(ai), PIN.get(x["mid"])
                if not C or not P: continue
                Z = ucuzlar(U, C, g, P[1])
                if Z is None: continue
                bak += 1; q = IZ[(ai, g)]
                for cz, od, ad, r, py in Z:
                    if cz in q: continue
                    q[cz] = now
                    YAZ.append(("INSERT OR IGNORE INTO iz VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (ai, g, cz, now, x["iid"], x["mac"], x["dk"], sk, od, ad, r, py)))
                    n = min(3, sum(1 for t in q.values() if now - t <= PENCERE))
                    log(f"UCUZ {x['mac']} {x['dk']:.0f}' {sk} · Volkano Üst {cz:g} @{od} · adil {ad} · değer {r} · güç {n}")
                    for k in range(1, n + 1):
                        if ("g", k) not in IZ[("s", ai, g)]:
                            IZ[("s", ai, g)][("g", k)] = now
                            YAZ.append(("INSERT OR IGNORE INTO s VALUES (?,?,?,?,?,?,?,?)", (ai, g, k, now, x["iid"], x["mac"], x["dk"], sk)))
                            threading.Thread(target=olc, args=(U, A, ai, g, k, x["iid"], now), daemon=True).start()
            SAY["bakilan"] = bak
            while YAZ: c.execute(*YAZ.popleft())
            if now - son > 60:
                for ai, x in M.items():
                    if ai in SK: c.execute("INSERT INTO mac (ai, iid, mac, ko, top, son) VALUES (?,?,?,?,?,?) ON CONFLICT(ai) DO UPDATE SET top=excluded.top, son=excluded.son", (ai, x["iid"], x["mac"], x["ko"], SK[ai], now))
                # bitti: 10 dk'dır canlıda yok ve en son başlamadan 105+ dk sonra görüldü (devre arasıyla ~90')
                c.execute("UPDATE mac SET bitti=1 WHERE bitti=0 AND ? - son > 600 AND son - ko > 6300", (now,))
                if now - son > 300: log("durum", dict(SAY), "·", A.durum(), "· sinyal", c.execute("SELECT COUNT(*) FROM s").fetchone()[0]); son = now
            c.commit()
        except Exception:
            traceback.print_exc()


def rapor():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    SN = c.execute("SELECT ai, MAX(top), MAX(bitti) FROM mac GROUP BY ai").fetchall(); FT = {a: (t, b) for a, t, b in SN}
    G = {(a, t): z for a, t, z in c.execute("SELECT ai, top, t FROM gol")}
    S = c.execute("SELECT ai, g, guc, t, iid, mac, dk FROM s ORDER BY t").fetchall(); O = {tuple(x[:4]): x[4:8] for x in c.execute("SELECT ai, g, guc, ofs, i05, i15, v05, v15 FROM o")}
    print(f"izlenen maç {len(SN)} · biten {sum(1 for x in SN if x[2])} · güç 1 / 2 / 3+ sinyali: {' / '.join(str(sum(1 for s in S if s[2] == k)) for k in (1, 2, 3))}")
    son = {}
    for ai, g, k, *_ in S: son[(ai, g)] = max(k, son.get((ai, g), 0))

    def tut(ai, g, ek):
        t, b = FT.get(ai, (None, 0))
        return None if t is None else True if t > g + ek else (False if b else None)

    roi = lambda X, v: f"{100*mean(((o - 1) * (.88 if v else 1)) if w else -1 for o, w in X):+.0f}%" if X else "-"
    for k in (1, 2, 3):
        X = [s for s in S if s[2] == k and son[(s[0], s[1])] == k or (k == 3 and s[2] == 3)]
        if not X: continue
        gs = [G[(s[0], s[1] + 1)] - s[3] for s in X if (s[0], s[1] + 1) in G]
        print(f"\n== VOLKANO GÜÇ {k}{'+' if k == 3 else ''} · {len(X)} sinyal · gol 10 sn içinde {sum(z <= 10 for z in gs)} · 90 sn içinde {sum(z <= 90 for z in gs)}")
        for ek, j, ad in ((.5, 0, "+1 gol"), (1.5, 1, "+2 gol")):
            W = [w for s in X if (w := tut(s[0], s[1], ek)) is not None]
            if W: print(f"  {ad}: tuttu %{100*mean(W):.0f} ({len(W)} sonuçlu)")
            for of in OFS:
                # sadece o anda hâlâ gol olmamışken alınabilen oranlar
                Y = [(O[(s[0], s[1], k, of)], tut(s[0], s[1], ek)) for s in X if (s[0], s[1], k, of) in O and G.get((s[0], s[1] + 1), 9e18) > s[3] + of and tut(s[0], s[1], ek) is not None]
                I, V = [(o[j], w) for o, w in Y if o[j]], [(o[j + 2], w) for o, w in Y if o[j + 2]]
                if Y: print(f"     {of:2} sn sonra: iddaa açık {len(I)}/{len(Y)}" + (f" · ort {mean(o for o, _ in I):.2f} · tuttu %{100*mean(w for _, w in I):.0f} · ROI {roi(I, 0)}" if I else "") + f"  |  Volkano açık {len(V)}/{len(Y)}" + (f" · ort {mean(o for o, _ in V):.2f} · vergili ROI {roi(V, 1)}" if V else ""))
    if not S: return
    bas = S[0][3]; I = defaultdict(list)
    for iid, t, g1, g2 in sqlite3.connect(f"file:{os.path.join(D, 'ucuz_bot.db')}?mode=ro", uri=True).execute("SELECT iid, t, g1, g2 FROM iz WHERE t > ? AND sinyal LIKE 'Üst%' ORDER BY t", (bas - 60,)): I[(iid, g1 + g2)].append(t)
    I2 = {k: next((b for a, b in zip(T, T[1:]) if b - a <= PENCERE), None) for k, T in I.items()}; V2 = {(s[4], s[1]): s[3] for s in S if s[2] == 2}; I2 = {k: t for k, t in I2.items() if t}
    F = [I2[k] - V2[k] for k in V2 if k in I2]
    print(f"\n== GÜÇ 2+ KİM ÖNCE: ikisinde de {len(F)} · sadece Volkano {len(V2) - len(F)} · sadece iddaa {len(I2) - len(F)}")
    if F: print(f"   Volkano iddaa'dan ortanca {median(F):+.0f} sn önce (+) / sonra (−) · Volkano önce %{100*mean(f > 0 for f in F):.0f}")
    print("\nKural: en az 100 sinyal, ROI artı ve iki yarıda da artı olmadan oynanmaz. iddaa ROI'si vergisiz.")


if __name__ == "__main__": {"calis": calis, "rapor": rapor}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
