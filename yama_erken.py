"""YAMA-ERKEN (20.12 kullanıcı): ERKEN UYARI kaydı — bahis yok, sadece kayıt.
Kafes analizi: Ucuz sinyallerinin %62'sinde değer sinyalden ~5 dk önce ≤0.70'e iniyor (kontrolde %6).
Taranan HER maçta: maç sonu Üst (skor+0.5 ve skor+1.5) çizgisinde iddaa değeri (iddaa Üst oranı × Pinnacle ihtimali)
60 sn boyunca ≤ ER_ESIK kalırsa 'erken' tablosuna kayıt + o anki Volkano oranı (Betradar eşleşmesiyle, arka planda).
10 dk sonra: o skorda Ucuz Üst sinyali geldi mi (kaç sn sonra), gol geldi mi (kaç sn sonra). Analiz: erken_analiz.py"""
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "def erken_izle(" not in s, "zaten var"
R = [('        L[-1].append(round(lam, 4))\n',
      '        L[-1].append(round(lam, 4))\n    _guvenli(erken_izle, iid, now, dk, g1, g2, lam)   # 20.12: erken uyarı kaydı\n'),
     ('    _KF["son_is"] = now\n', '    _KF["son_is"] = now\n    _guvenli(erken_dok, c, now)   # 20.12: erken uyarı tablosu\n')]
for a, b in R:
    assert s.count(a) == 1, "yok: " + a[:50]
    s = s.replace(a, b)
F = r'''ER_ESIK, ER_SURE, ER_COZ = 0.60, 60, 600   # 20.12 erken uyarı: değer ≤0.60 · 60 sn kalıcı · 10 dk sonra sonuç
_ER = {"alt": {}, "yeni": [], "yazildi": set()}


def erken_izle(iid, now, dk, g1, g2, lam):
    """her turda: skor+0.5 / skor+1.5 Üst çizgisinin iddaa değeri; 60 sn ≤ER_ESIK kalırsa olay (her maç+skor+çizgi bir kez)"""
    S = _KF.get(iid)
    if not S or S[-1][0] != now:
        return
    P, g = S[-1][5] or {}, g1 + g2
    for L in (g + 0.5, g + 1.5):
        m = P.get(f"14|{L}") or P.get(f"14|{L:g}")
        a = (iid, g1, g2, L)
        try:
            u = float((m[1] or {}).get("Üst")) if m and m[0] == 1 else None
        except (TypeError, ValueError):
            u = None
        v = u / PC._ust_adil(L, g, lam) if u else None
        if v is None or v > ER_ESIK:
            _ER["alt"].pop(a, None)
            continue
        t0 = _ER["alt"].setdefault(a, now)
        if now - t0 >= ER_SURE and a not in _ER["yazildi"]:
            _ER["yazildi"].add(a)
            x = {"iid": iid, "t": now, "t0": t0, "dk": dk, "g1": g1, "g2": g2, "L": L, "oran": u, "deger": round(v, 3), "lam": lam, "vk": None}
            _ER["yeni"].append(x)
            import threading
            threading.Thread(target=_erken_vk, args=(x,), daemon=True).start()


def _erken_vk(x):
    """o anki Volkano Üst oranı (Betradar eşleşmesi, vk_canli._vk_betradar) — sadece okur"""
    try:
        import vk_canli as K
        pz, _, _ = K._vk_betradar({"iid": x["iid"], "mac": str(x["iid"])})
        o = ((pz or {}).get("18") or {}).get(str(float(x["L"]))) or {}
        x["vk"] = (o.get("OVER") or {}).get("od")
    except Exception:
        pass


def erken_dok(c, now):
    if not _ER.get("_tablo"):
        c.execute("""CREATE TABLE IF NOT EXISTS erken (id INTEGER PRIMARY KEY AUTOINCREMENT, iid INTEGER, t INTEGER, t0 INTEGER, dk REAL,
                     g1 INTEGER, g2 INTEGER, L REAL, oran REAL, deger REAL, lam REAL, vk REAL, sinyal_t INTEGER, gol_t INTEGER, cozuldu INTEGER DEFAULT 0)""")
        _ER["_tablo"] = 1
    Y, _ER["yeni"] = _ER["yeni"], []
    for x in Y:
        if x["vk"] is None and now - x["t"] < 20:      # Volkano oranı arka planda geliyor — bir tur daha bekle
            _ER["yeni"].append(x)
            continue
        c.execute("INSERT INTO erken (iid, t, t0, dk, g1, g2, L, oran, deger, lam, vk) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (x["iid"], x["t"], x["t0"], x["dk"], x["g1"], x["g2"], x["L"], x["oran"], x["deger"], x["lam"], x["vk"]))
    for rid, iid, t, g1, g2 in c.execute("SELECT id, iid, t, g1, g2 FROM erken WHERE cozuldu=0 AND t < ?", (now - ER_COZ,)).fetchall():
        r = c.execute("SELECT MIN(t) FROM iz WHERE iid=? AND g1=? AND g2=? AND sinyal LIKE 'Üst%' AND t >= ? AND t <= ?", (iid, g1, g2, t - 120, t + ER_COZ)).fetchone()
        gol = c.execute("SELECT MIN(t) FROM skor WHERE iid=? AND g1 + g2 > ? AND t >= ?", (iid, g1 + g2, t)).fetchone()
        c.execute("UPDATE erken SET sinyal_t=?, gol_t=?, cozuldu=1 WHERE id=?", (r[0] if r else None, gol[0] if gol else None, rid))
    if len(_ER["yazildi"]) > 5000:
        _ER["yazildi"].clear()


'''
i = s.index("def tur(c")
s = s[:i] + F + s[i:]
open(p, "w").write(s)
print("YAMA-ERKEN TAMAM")
