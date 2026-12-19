import re, sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "def on_iz_yaz(" not in s, "zaten var"
s, n = re.subn(r"^_coklu = \{\}[^\n]*$", lambda m: m.group(0) + "\n_ON = {}             # 19.12: sinyal öncesi işaret kaydı (on_iz) durumu", s, count=1, flags=re.M)
assert n == 1, "_coklu yok"
a = "for L, (u_, _a) in CZ.items():                  # 03.12 kullanıcı"
assert s.count(a) == 1, "CZ döngüsü yok"
m = re.search(r"^([ \t]+)" + re.escape(a), s, flags=re.M)
ind = m.group(1)
s = s[:m.start()] + f'{ind}_guvenli(on_iz_yaz, c, e["i"], now, dk, g1, g2, d, CZ, lam)   # 19.12: sadece kayıt (sinyal öncesi işaret araştırması)\n' + s[m.start():]
F = '''def on_iz_yaz(c, iid, now, dk, g1, g2, d, CZ, lam):
    """19.12 kullanıcı: SİNYAL ÖNCESİ işaret araştırması — SADECE KAYIT (bahis, kart, sinyal yok).
    Her turda: en düşük Üst değeri <= 0.70 ise, ya da maç sonu A/Ü pazarı (st 14) kapalıysa / az önce kapalıydıysa on_iz'e bir satır."""
    if not _ON.get("_tablo"):
        c.execute("CREATE TABLE IF NOT EXISTS on_iz (iid INTEGER, t INTEGER, dk REAL, g1 INTEGER, g2 INTEGER, rmin REAL, acik INTEGER, kapali INTEGER, js TEXT)")
        c.execute("CREATE INDEX IF NOT EXISTS on_iz_i ON on_iz (iid, t)")
        _ON["_tablo"] = 1
    M = [m for m in d.get("m", []) if str(m.get("st")) == "14"]
    kapali = sum(1 for m in M if m.get("s") != 1) + (0 if M else 1)
    g, rmin, U = g1 + g2, 9.0, {}
    for L, (u, _a) in CZ.items():
        if L <= g or not u or u <= 1:
            continue
        try:
            p = 1 / PC._ust_adil(L, g, lam)
        except Exception:
            continue
        if 0.02 <= p <= 0.98:
            U[str(L)] = [u, round(u * p, 3)]
            rmin = min(rmin, u * p)
    onceki = _ON.get(iid)
    _ON[iid] = kapali
    if rmin <= 0.70 or kapali or onceki:
        c.execute("INSERT INTO on_iz VALUES (?,?,?,?,?,?,?,?,?)",
                  (iid, now, dk, g1, g2, round(rmin, 3) if rmin < 9 else None, len(M) - (kapali if M else 0), kapali, json.dumps(U)))


'''
i = s.index("def tur(c")
s = s[:i] + F + s[i:]
open(p, "w").write(s)
print("YAMA-ON TAMAM")
