"""29.12 kullanıcı onayı: İddaa Sinyal ALTERNATİF (0-30 dk, tip ana) sinyallerinde Volkano canlı TAKIM TOPLAM GOL ÜST oranını kaydeder. BAHİS YOK.
İddaa Sinyal koduna dokunmaz; data/iddaa_sinyal.db'yi salt okur.
Pazar: Betradar 19 = ev toplam, 20 = dep toplam (vk_takim_kesif ile doğrulandı). Çizgi = takımın sinyaldeki golü + 0.5.
Zaman (kullanıcıya söylendi): sinyali görünce (ofs 0) ve sinyalden 60 sn sonra (ofs 60). Tur 15 sn. Gecikme sn olarak yazılır.
durum: ok · yok (pazar/çizgi yok, kilitli olabilir) · gol (Volkano'da en düşük çizgi > çizgi: gol olmuş) · eslesmedi (Volkano'da maç bulunamadı)
  python3 alt_vk.py calis · python3 alt_vk.py rapor"""
import json, os, sqlite3, sys, time, traceback
KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
SDB = os.path.join(KOK, "data", "iddaa_sinyal.db")
DB = os.path.join(KOK, "data", "alt_vk.db")
TUR, OFS, MAKS_YAS = 15, (0, 60), 300


def log(*a):
    print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS v (key TEXT, ofs INTEGER, t INTEGER, gecikme INTEGER, mac TEXT, yon TEXT, cz REAL,
                 ust REAL, alt REAL, durum TEXT, cizgiler TEXT, PRIMARY KEY (key, ofs))""")
    try:
        c.execute("ALTER TABLE v ADD COLUMN src TEXT")       # 'akis' = canlı akış (30.12); boş = eski, bayat sayfa, raporda sayılmaz
    except sqlite3.OperationalError:
        pass
    c.commit()
    return c


AK = {}


def akis(mid):
    """pazar başına ayrı canlı akış (vk_akis.py aynen, sadece pazar no farklı)"""
    if mid not in AK:
        import importlib.util
        sp = importlib.util.spec_from_file_location("vk_akis_" + mid, os.path.join(KOK, "vk_akis.py"))
        m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); m.PZ = mid; m.basla(); AK[mid] = m
    return AK[mid]


def vk_takim(iid, mac, g1, g2, yon):
    import vk_canli as K
    _, _, m = K._vk_betradar({"mac": mac, "iid": iid, "g1": g1, "g2": g2, "key": f"{iid}|alt"})      # sadece maç numarası için
    if not m or not m.get("ai"):
        return None, None, "eslesmedi", ""
    mid = "19" if yon == "EV" else "20"
    cz = (g1 if yon == "EV" else g2) + 0.5
    P = akis(mid).cizgiler(m["ai"])
    if P is None:
        return None, None, "bekle", ""                       # akış bu maçı henüz vermedi
    L = sorted(P)
    u, a = (e[0] if e and e[1] == "O" else None for e in ((P.get(cz) or {}).get(t) for t in ("over", "under")))
    if u:
        return float(u), (float(a) if a else None), "ok", json.dumps(L)
    return None, None, ("gol" if L and min(L) > cz else "yok"), json.dumps(L)


def tur(c):
    now = int(time.time())
    s = sqlite3.connect(f"file:{SDB}?mode=ro", uri=True, timeout=30)
    R = s.execute("SELECT key, t, iid, mac, dk, g1, g2, yon FROM s WHERE tip='ana' AND dk < 31 AND t > ?", (now - MAKS_YAS,)).fetchall()
    s.close()
    for key, t, iid, mac, dk, g1, g2, yon in R:
        for o in OFS:
            if now < t + o or c.execute("SELECT 1 FROM v WHERE key=? AND ofs=?", (key, o)).fetchone():
                continue
            try:
                u, a, d, L = vk_takim(iid, mac, g1, g2, yon)
            except Exception as e:
                u, a, d, L = None, None, "hata", repr(e)[:80]
            if d == "bekle":
                if now - t - o < 45:
                    break                                    # sonraki turda yeniden dene
                d = "yok"
            cz = (g1 if yon == "EV" else g2) + 0.5
            c.execute("INSERT OR IGNORE INTO v (key, ofs, t, gecikme, mac, yon, cz, ust, alt, durum, cizgiler, src) VALUES (?,?,?,?,?,?,?,?,?,?,?,'akis')", (key, o, now, now - t, mac, yon, cz, u, a, d, L))
            c.commit()
            log(f"{'ilk' if o == 0 else '60sn'} · {mac} · {yon} Üst {cz:g} · Volkano {u or '-'} · {d} · gecikme {now - t} sn")
            break                                             # aynı turda ikinci ofs'u alma


def rapor():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    s = sqlite3.connect(f"file:{SDB}?mode=ro", uri=True)
    S = {k: (kaz, pin, gs) for k, kaz, pin, gs in s.execute("SELECT key, kaz, pin, gol_sn FROM s WHERE tip='ana' AND dk < 31")}
    V = c.execute("SELECT key, ofs, ust, durum, gecikme FROM v WHERE src='akis'").fetchall()
    print(f"kayıt {len(V)} · sinyal {len({v[0] for v in V})}")
    for o in OFS:
        X = [v for v in V if v[1] == o]
        if not X:
            continue
        D = {}
        for v in X:
            D[v[3]] = D.get(v[3], 0) + 1
        print(f"\n== {'sinyal anı' if o == 0 else '60 sn sonra'} · {len(X)} · ort. gecikme {sum(v[4] for v in X)/len(X):.0f} sn · durum {D}")
        for ad, a, b in (("adil <2.2", 1.0, 2.2), ("adil 2.2+", 2.2, 99), ("hepsi", 1.0, 99)):
            Y = [v for v in X if v[3] == "ok" and v[0] in S and S[v[0]][0] is not None and S[v[0]][1] and a <= 1 / S[v[0]][1] < b]
            if not Y:
                continue
            w = sum(S[v[0]][0] for v in Y)
            roi = sum((v[2] - 1) if S[v[0]][0] else -1 for v in Y)
            fark = sum(v[2] * S[v[0]][1] for v in Y) / len(Y)
            print(f"  {ad:10} {len(Y):4} · tuttu %{100*w/len(Y):.0f} · ort. Volkano {sum(v[2] for v in Y)/len(Y):.2f} · Volkano/adil {fark:.2f} · Volkano ROI {100*roi/len(Y):+.1f}%")


def calis():
    c = db(); akis("19"); akis("20")
    log("başladı · alternatif sinyaller (0-30 dk) · Volkano takım toplam Üst · ofs 0 / 60 sn · tur 15 sn")
    while True:
        try:
            tur(c)
        except Exception:
            traceback.print_exc()
        time.sleep(TUR)


if __name__ == "__main__":
    {"calis": calis, "rapor": rapor}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
