import re, sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "def adil_kaydet(" not in s, "zaten var"
s, n = re.subn(r"^_coklu = \{\}[^\n]*$", lambda m: m.group(0) + "\n_ADIL = {}           # 19.12: maç başına Pinnacle adil Üst oranları (vk_canli okur)", s, count=1, flags=re.M)
assert n == 1, "_coklu yok"
a = "for L, (u_, _a) in CZ.items():                  # 03.12 kullanıcı"
assert s.count(a) == 1, "CZ döngüsü yok"
m = re.search(r"^([ \t]+)" + re.escape(a), s, flags=re.M)
s = s[:m.start()] + f'{m.group(1)}_guvenli(adil_kaydet, e["i"], now, dk, g1, g2, lam)   # 19.12: anlık Pinnacle adil oran (bot oynama anında kullanır)\n' + s[m.start():]
M = list(re.finditer(r"^([ \t]+)c\.commit\(\)[ \t]*\n[ \t]*try:[ \t]*\n[ \t]*liste_yaz\(\)", s, flags=re.M))
assert len(M) == 1, "commit/liste_yaz yok"
m = M[0]
s = s[:m.start()] + f"{m.group(1)}_guvenli(adil_dok)   # 19.12: data/ucuz_adil.json\n" + s[m.start():]
F = '''def adil_kaydet(iid, now, dk, g1, g2, lam):
    """19.12 kullanıcı 'oynayacağı zamanki duruma göre adil oran': Pinnacle (7M) gol beklentisinden skor+0.5 ... skor+4.5 Üst adil oranı"""
    g = g1 + g2
    A = {}
    for k in range(5):
        L = g + 0.5 + k
        try:
            A[str(L)] = round(PC._ust_adil(L, g, lam), 3)
        except Exception:
            pass
    _ADIL[str(iid)] = {"t": now, "g": [g1, g2], "dk": dk, "a": A}


def adil_dok():
    import os
    now = time.time()
    for k in [k for k, v in _ADIL.items() if now - v["t"] > 600]:
        del _ADIL[k]
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ucuz_adil.json")
    json.dump(_ADIL, open(yol + ".tmp", "w")); os.replace(yol + ".tmp", yol)


'''
i = s.index("def tur(c")
s = s[:i] + F + s[i:]
open(p, "w").write(s)
print("YAMA-ADIL TAMAM")
