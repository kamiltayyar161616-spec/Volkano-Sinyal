"""30.12 kullanıcı: "iddaa'nın değil Volkano'nun oranlarına bakacağız". SADECE KAYIT, bahis yok, bota dokunmaz.
Sinyalden sonra Volkano'nun CANLI Üst oranı nasıl gidiyor? (30.12 öğleden sonra: Volkano CANLI AKIŞI, vk_akis.py; önceki kayıtlar bayat sayfadandı, raporda sayılmaz)
Sinyaller: Ucuz A/Ü güç 2 ve 3+ (aynı maç+skor, 120 sn içinde Üst sinyali sayısı) · İddaa Sinyal ana.
Anlar: sinyalden 0, 1, 2, 3, 5, 7, 10, 15 dk sonra. Çizgiler: sinyal skoru +0.5 (1 gol daha) ve +1.5 (2 gol daha). Tarama 5 sn.
  python3 bekle_vk.py calis · rapor"""
import os, sqlite3, sys, time, traceback
from collections import defaultdict
KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
D = os.path.join(KOK, "data"); OFS = (0, 60, 120, 180, 300, 420, 600, 900); TUR = 5


def ro(p): return sqlite3.connect(f"file:{os.path.join(D, p)}?mode=ro", uri=True, timeout=30)
def log(*a): print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    c = sqlite3.connect(os.path.join(D, "bekle_vk.db"), timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS s (key TEXT PRIMARY KEY, kaynak TEXT, iid INTEGER, t INTEGER, mac TEXT, dk REAL, g1 INTEGER, g2 INTEGER, guc INTEGER)")
    c.execute("""CREATE TABLE IF NOT EXISTS o (key TEXT, ofs INTEGER, t INTEGER, u05 REAL, u15 REAL, enaz REAL, durum TEXT, PRIMARY KEY (key, ofs))""")
    try: c.execute("ALTER TABLE o ADD COLUMN src TEXT")      # 'akis' = canlı akış; boş = eski, bayat sayfa
    except sqlite3.OperationalError: pass
    c.commit()
    return c


def sinyaller(c, now):
    bas = now - 960; G = defaultdict(list)
    for iid, t, mac, dk, g1, g2 in ro("ucuz_bot.db").execute("SELECT iid, t, mac, dk, g1, g2 FROM iz WHERE t > ? AND sinyal LIKE 'Üst%' ORDER BY t", (bas,)):
        G[(iid, g1, g2)].append((t, mac, dk))
    for (iid, g1, g2), X in G.items():
        for j in range(len(X) - 1):                          # güç 2 olduğu an = sinyal anı
            if X[j + 1][0] - X[j][0] <= 120:
                t0 = X[j + 1][0]; n = sum(1 for x in X if X[j][0] <= x[0] <= X[j][0] + 120)
                c.execute("INSERT INTO s VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET guc=MAX(guc, excluded.guc)", (f"u|{iid}|{g1}-{g2}", "ucuz", iid, t0, X[j][1], X[j][2], g1, g2, n)); break
    for iid, t, mac, dk, g1, g2, n in ro("iddaa_sinyal.db").execute("SELECT iid, COALESCE(t_ek, t), mac, dk, g1, g2, n FROM s WHERE tip='ana' AND t > ?", (bas,)):
        c.execute("INSERT OR IGNORE INTO s VALUES (?,?,?,?,?,?,?,?,?)", (f"i|{iid}|{g1}-{g2}", "iddaa", iid, t, mac, dk, g1, g2, n))
    c.commit()


def oran(iid, mac, g1, g2):
    import vk_canli as K, vk_akis as A
    _, _, m = K._vk_betradar({"mac": mac, "iid": iid, "g1": g1, "g2": g2, "key": f"{iid}|bekle"})   # sadece maç numarası için
    if not m or not m.get("ai"): return None, None, None, "maç/pazar yok"
    C = A.cizgiler(m["ai"])
    if C is None: return None                                # akış hazır değil: bu tur atla, 45 sn içinde yeniden dener
    U = {cz: x["over"][0] for cz, x in C.items() if "over" in x and x["over"][1] == "O" and (x["over"][0] or 0) > 1}
    g = g1 + g2; en = min(U) if U else None
    return U.get(g + .5), U.get(g + 1.5), en, "kilitli" if en is None else "gol" if en > g + .5 else "ok"


def tur(c):
    now = int(time.time()); sinyaller(c, now)
    for key, iid, t, mac, g1, g2 in c.execute("SELECT key, iid, t, mac, g1, g2 FROM s WHERE t > ?", (now - 960,)).fetchall():
        var = {o for (o,) in c.execute("SELECT ofs FROM o WHERE key=?", (key,))}
        o = next((o for o in reversed(OFS) if time.time() >= t + o), None)   # sadece içinde bulunulan an; kaçan an geriye dönük yazılmaz
        if o is None or o in var or time.time() - t - o > 45: continue
        try: r = oran(iid, mac, g1, g2)
        except Exception as e: r = (None, None, None, "hata " + repr(e)[:60])
        if r is None: continue
        c.execute("INSERT OR IGNORE INTO o (key, ofs, t, u05, u15, enaz, durum, src) VALUES (?,?,?,?,?,?,?,'akis')", (key, o, int(time.time()), *r)); c.commit()
        log(f"{mac[:34]} {g1}-{g2} · +{o//60} dk · +1 gol @{r[0] or '-'} · +2 gol @{r[1] or '-'} · {r[3]}")


def calis():
    import vk_akis as A
    A.basla(); c = db(); log("başladı (sadece Volkano oran kaydı, canlı akıştan, bahis yok)")
    while True:
        try: tur(c)
        except Exception: traceback.print_exc()
        time.sleep(TUR)


def rapor():
    c = ro("bekle_vk.db"); FT = {}
    for p, q in (("ucuz_bot.db", "SELECT iid, MAX(h), MAX(a) FROM iz WHERE h IS NOT NULL GROUP BY iid"), ("iddaa_sinyal.db", "SELECT iid, MAX(h), MAX(a) FROM s WHERE h IS NOT NULL GROUP BY iid")):
        for i, h, a in ro(p).execute(q): FT[i] = h + a
    S = {k: (("İddaa Sinyal" if ka == "iddaa" else "Ucuz güç 3+" if n >= 3 else "Ucuz güç 2"), i, g1 + g2, t) for k, ka, i, g1, g2, n, t in c.execute("SELECT key, kaynak, iid, g1, g2, guc, t FROM s")}
    O = [x for x in c.execute("SELECT key, ofs, u05, u15, durum FROM o WHERE src='akis'") if x[0] in S and S[x[0]][1] in FT]
    print(f"sayılmayan eski (bayat) kayıt {c.execute('SELECT COUNT(*) FROM o WHERE src IS NULL').fetchone()[0]}")
    print(f"sinyal {len(S)} · sonuçlu {len({x[0] for x in O})}\nROI %12 vergiden sonra, Volkano'nun o anki açık oranıyla. 'gereken' = başa baş oranı.")
    m = sorted(S[x[0]][3] for x in O); m = m[len(m) // 2] if m else 0
    for ad in ("Ucuz güç 3+", "Ucuz güç 2", "İddaa Sinyal"):
        for col, ek, yz in ((2, .5, "+1 GOL"), (3, 1.5, "+2 GOL")):
            print(f"\n== {ad} · {yz}\n   {'an':8}{'kayıt':>6}{'açık':>6}{'tuttu':>7}{'ort.oran':>10}{'gereken':>9}{'ROI':>8}   eski / yeni yarı")
            for of in OFS:
                T = [x for x in O if x[1] == of and S[x[0]][0] == ad]; X = [(x[col], FT[S[x[0]][1]] > S[x[0]][2] + ek, S[x[0]][3]) for x in T if x[col]]
                if not X: continue
                w = sum(z[1] for z in X) / len(X); R = lambda L: f"{100*sum((o - 1) * .88 if k else -1 for o, k, _ in L)/len(L):+.0f}%" if L else "-"
                print(f"   +{of//60:<2} dk  {len(T):>6}{len(X):>6}{100*w:>6.0f}%{sum(z[0] for z in X)/len(X):>10.2f}{(1 + (1/w - 1)/.88 if w else 0):>9.2f}{R(X):>8}   {R([z for z in X if z[2] < m])} / {R([z for z in X if z[2] >= m])}")


if __name__ == "__main__": {"calis": calis, "rapor": rapor}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
