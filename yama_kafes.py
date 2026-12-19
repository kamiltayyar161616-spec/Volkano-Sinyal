import re, sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "def kafes_ekle(" not in s, "zaten var"
s, n = re.subn(r"^_coklu = \{\}[^\n]*$", lambda m: m.group(0) + "\n_KF = {\"son_iz\": 0, \"son_is\": 0, \"kontrol\": 0}   # 19.12: kafes (sinyal öncesi iddaa gözlemi)", s, count=1, flags=re.M)
assert n == 1, "_coklu yok"
a = 'if e["i"] in _coklu and _coklu[e["i"]]["skor"] != f"{g1}-{g2}":'
assert s.count(a) == 1, "skor satırı yok"
m = re.search(r"^([ \t]+)" + re.escape(a), s, flags=re.M)
s = s[:m.start()] + f'{m.group(1)}_guvenli(kafes_ekle, e["i"], now, dk, g1, g2, d)   # 19.12: kafes — iddaa maç anlık görüntüsü (RAM, son 6 dk)\n' + s[m.start():]
M = list(re.finditer(r"^([ \t]+)c\.commit\(\)[ \t]*\n[ \t]*try:[ \t]*\n[ \t]*liste_yaz\(\)", s, flags=re.M))
assert len(M) == 1, "commit/liste_yaz yok"
m = M[0]
s = s[:m.start()] + f"{m.group(1)}_guvenli(kafes_dok, c, now)   # 19.12: yeni sinyal gelen maçların son 6 dk'sını diske yaz\n" + s[m.start():]
F = r'''KF_SURE = 360        # 19.12: kafes — her maçın son 6 dk iddaa görüntüsü RAM'de


def kafes_ekle(iid, now, dk, g1, g2, d):
    """19.12 kullanıcı 'iddaa kafesteki kuş': her turda maçın BÜTÜN iddaa pazarları (açık/kapalı + oranlar) + skor/dakika/sc -> RAM (son 6 dk).
    Diske sadece sinyal gelince yazılır (kafes_dok). Bahis/kart/sinyal YOK — sadece gözlem."""
    P = {}
    for m in d.get("m", []) or []:
        k = f"{m.get('st')}|{m.get('sov') or ''}"
        P[k] = [m.get("s"), {str(x.get("n")): x.get("odd") for x in (m.get("o") or [])}]
    L = _KF.setdefault(iid, [])
    L.append([now, dk, g1, g2, d.get("sc"), P])
    while L and now - L[0][0] > KF_SURE:
        L.pop(0)


def kafes_dok(c, now):
    """Yeni Ucuz (iz) ve İddaa Sinyal (s) sinyalleri -> o maçın RAM'deki son 6 dk'sı kafes tablosuna (zlib JSON). 10 dk'da bir rastgele maç = kontrol."""
    import random
    import zlib
    if not _KF.get("_tablo"):
        c.execute("CREATE TABLE IF NOT EXISTS kafes (iid INTEGER, t INTEGER, kaynak TEXT, anahtar TEXT, n INTEGER, z BLOB)")
        c.execute("CREATE INDEX IF NOT EXISTS kafes_i ON kafes (iid, t)")
        _KF["_tablo"] = 1
        _KF["son_iz"] = _KF["son_is"] = now
    Y = [(i, "ucuz", f"{s_}") for i, s_ in c.execute("SELECT DISTINCT iid, sinyal FROM iz WHERE t > ?", (_KF["son_iz"],))]
    _KF["son_iz"] = now
    try:
        import os
        yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "iddaa_sinyal.db")
        k2 = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, timeout=5)
        Y += [(i, "iddaa_sinyal", k) for i, k in k2.execute("SELECT iid, key FROM s WHERE COALESCE(t_ek, t) > ?", (_KF["son_is"],))]
        k2.close()
    except Exception:
        pass
    _KF["son_is"] = now
    if now - _KF["kontrol"] >= 600:
        A = [i for i in _KF if isinstance(i, int) and len(_KF[i]) >= 10]
        if A:
            Y.append((random.choice(A), "kontrol", ""))
        _KF["kontrol"] = now
    gor = set()
    for iid, kay, ana in Y:
        if (iid, kay) in gor or not _KF.get(iid):
            continue
        gor.add((iid, kay))
        L = _KF[iid]
        c.execute("INSERT INTO kafes VALUES (?,?,?,?,?,?)",
                  (iid, now, kay, ana, len(L), zlib.compress(json.dumps(L, ensure_ascii=False, default=str).encode(), 6)))


'''
i = s.index("def tur(c")
s = s[:i] + F + s[i:]
open(p, "w").write(s)
print("YAMA-KAFES TAMAM")
