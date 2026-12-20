"""YAMA-ERKEN2 (20.12): erken uyarı Ucuz sinyalinin KENDİ ölçüsüne bağlandı.
Ucuz sinyali: her Üst yarım çizgide r = iddaa Üst oranı × Pinnacle ihtimali ≤ ESIK -> o çizgi sinyal; güç = aynı anda kaç çizgi.
Erken uyarı (yaklaşma): dk < 75, güç henüz < 3 ama ESIK + ER_PAY altına inen Üst çizgi sayısı ≥ 3, iki tur üst üste -> kayıt (maç+skor bir kez).
Kayıt: Üst skor+0.5 iddaa oranı/değeri + Volkano oranı. Sonuç: güç 3+ (aynı skorda 3. farklı çizgi) kaç sn sonra geldi, gol kaç sn sonra.
Eski (değer ≤0.60) kayıtlar tablo içinde tip NULL olarak kalır; yeni kayıtlar tip='yak'. Bahis yok."""
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "YAMA-ERKEN2" not in s, "zaten var"
a, b = s.index("def erken_izle("), s.index("def _erken_vk(")
s = s[:a] + r'''def erken_izle(iid, now, dk, g1, g2, lam):
    """YAMA-ERKEN2: güç 3+ sinyaline YAKLAŞMA — ESIK + ER_PAY altındaki Üst yarım çizgi sayısı ≥3 iken gerçek sinyal güç < 3"""
    S = _KF.get(iid)
    if not S or S[-1][0] != now or (dk or 0) >= ER_DK:
        return
    P, g = S[-1][5] or {}, g1 + g2
    n_sin = n_yak = 0
    for k, m in P.items():
        if not k.startswith("14|") or not m or m[0] != 1:
            continue
        try:
            L = float(k.split("|")[1]); u = float((m[1] or {}).get("Üst"))
        except (TypeError, ValueError, IndexError):
            continue
        if L <= g or abs(L * 2 - round(L * 2)) > 1e-9 or round(L * 2) % 2 == 0 or u <= 1:
            continue
        r = u / PC._ust_adil(L, g, lam)
        n_sin += r <= ESIK
        n_yak += r <= ESIK + ER_PAY
    a = (iid, g1, g2)
    if n_sin >= 3 or n_yak < 3:
        _ER["alt"].pop(a, None)
        return
    onceki = _ER["alt"].get(a)
    _ER["alt"][a] = (onceki[0] if onceki else now, (onceki[1] if onceki else 0) + 1)
    if _ER["alt"][a][1] >= 2 and a not in _ER["yazildi"]:
        _ER["yazildi"].add(a)
        L = g + 0.5
        m = P.get(f"14|{L}") or P.get(f"14|{L:g}")
        try:
            u = float((m[1] or {}).get("Üst")) if m and m[0] == 1 else None
        except (TypeError, ValueError):
            u = None
        x = {"iid": iid, "t": now, "t0": _ER["alt"][a][0], "dk": dk, "g1": g1, "g2": g2, "L": L, "oran": u,
             "deger": round(u / PC._ust_adil(L, g, lam), 3) if u else None, "lam": lam, "vk": None, "n_sin": n_sin, "n_yak": n_yak}
        _ER["yeni"].append(x)
        import threading
        threading.Thread(target=_erken_vk, args=(x,), daemon=True).start()


''' + s[b:]
a, b = s.index("def erken_dok("), s.index("def tur(c")
s = s[:a] + r'''def erken_dok(c, now):
    if not _ER.get("_tablo2"):
        c.execute("""CREATE TABLE IF NOT EXISTS erken (id INTEGER PRIMARY KEY AUTOINCREMENT, iid INTEGER, t INTEGER, t0 INTEGER, dk REAL,
                     g1 INTEGER, g2 INTEGER, L REAL, oran REAL, deger REAL, lam REAL, vk REAL, sinyal_t INTEGER, gol_t INTEGER, cozuldu INTEGER DEFAULT 0)""")
        var = [r_[1] for r_ in c.execute("PRAGMA table_info(erken)")]
        for k_, t_ in (("tip", "TEXT"), ("n_sin", "INTEGER"), ("n_yak", "INTEGER")):
            if k_ not in var:
                c.execute(f"ALTER TABLE erken ADD COLUMN {k_} {t_}")
        _ER["_tablo2"] = 1
    Y, _ER["yeni"] = _ER["yeni"], []
    for x in Y:
        if x["vk"] is None and now - x["t"] < 20:
            _ER["yeni"].append(x)
            continue
        c.execute("INSERT INTO erken (iid, t, t0, dk, g1, g2, L, oran, deger, lam, vk, tip, n_sin, n_yak) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (x["iid"], x["t"], x["t0"], x["dk"], x["g1"], x["g2"], x["L"], x["oran"], x["deger"], x["lam"], x["vk"], "yak", x["n_sin"], x["n_yak"]))
    for rid, iid, t, g1, g2 in c.execute("SELECT id, iid, t, g1, g2 FROM erken WHERE cozuldu=0 AND t < ?", (now - ER_COZ,)).fetchall():
        gor, t3 = set(), None
        for tt, sn in c.execute("SELECT t, sinyal FROM iz WHERE iid=? AND g1=? AND g2=? AND sinyal LIKE 'Üst%' AND t >= ? AND t <= ? ORDER BY t",
                                (iid, g1, g2, t - 600, t + ER_COZ)):
            gor.add(sn)
            if len(gor) >= 3:
                t3 = tt
                break
        gol = c.execute("SELECT MIN(t) FROM skor WHERE iid=? AND g1 + g2 > ? AND t >= ?", (iid, g1 + g2, t)).fetchone()
        c.execute("UPDATE erken SET sinyal_t=?, gol_t=?, cozuldu=1 WHERE id=?", (t3, gol[0] if gol else None, rid))
    if len(_ER["yazildi"]) > 5000:
        _ER["yazildi"].clear()


''' + s[b:]
a = 'ER_ESIK, ER_SURE, ER_COZ = 0.60, 60, 600'
assert s.count(a) == 1
s = s.replace(a, a + "\nER_PAY, ER_DK = 0.08, 75   # YAMA-ERKEN2: ESIK + 0.08 altına inen Üst çizgi ≥3 (güç 3'e yaklaşma) · 75. dk'dan önce")
open(p, "w").write(s)
print("YAMA-ERKEN2 TAMAM")
