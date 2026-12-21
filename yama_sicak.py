"""YAMA-SICAK (21.12 kullanıcı: 'bot hâlâ geç kalıyor'): SICAK MAÇ taraması.
Tam tarama (bütün canlı maçlar) ~20 sn sürüyor; bir Üst çizginin değeri ≤ SICAK_ESIK (0.60) olan maç 5 dk 'sıcak' listeye girer.
Sıcak maçlar 5 sn'de bir yeniden işlenir: tam tarama SIRASINDA araya sıkıştırılarak ve iki tam tarama ARASINDAKİ beklemede.
Sinyal mantığı, eşik, kayıt AYNI — sadece sıcak maçlar daha sık bakılır (güç 2/3 anı 15-20 sn daha erken yakalanır).
Dönüşüm sunucudaki tur() metninin kendisine uygulanır (gövde iç fonksiyona alınır; dış 'continue' -> 'return')."""
import re, sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "YAMA-SICAK" not in s, "zaten var"
a, z = s.index("def tur(c):\n"), s.index("\n\ndef _goaloo(")
T = s[a:z].split("\n")
i0 = T.index('    for e in EVL["I"]:')
i1 = max(i for i, x in enumerate(T) if x == "        time.sleep(0.15)")
govde = T[i0 + 1:i1]
Y = []
for x in govde:
    if x == "            continue":
        x = "            return"
    x = re.sub(r"\bn_mac \+= 1", 'S_["mac"] += 1', x)
    x = re.sub(r"\bn_esl \+= 1", 'S_["esl"] += 1', x)
    x = re.sub(r"\bn_pin \+= 1", 'S_["pin"] += 1', x)
    x = re.sub(r"\byeni \+= 1", 'S_["yeni"] += 1', x)
    Y.append(("    " + x) if x.strip() else x)
    if x.strip() == "r = od * p":
        Y.append(" " * (len(x) - len(x.lstrip()) + 4) + 'if nn == "Üst" and r <= SICAK_ESIK:   # YAMA-SICAK')
        Y.append(" " * (len(x) - len(x.lstrip()) + 8) + "SICAK[e[\"i\"]] = now + SICAK_SURE")
assert any("SICAK[" in y for y in Y), "r = od * p yok"
bas = T[:i0]
j = bas.index('    n_mac = n_esl = n_pin = yeni = 0')
bas[j] = '    S_ = {"mac": 0, "esl": 0, "pin": 0, "yeni": 0}'
bas[0] = "def tur(c, sadece=None):   # YAMA-SICAK: sadece=set -> yalnız o maçlar (sıcak tarama)"
k = bas.index("    program()")
bas[k] = "    if sadece is None:\n        program()"
yeni_tur = bas + [
    "",
    "    def isle(e, now):",
] + Y + [
    "",
    "    son_sicak = time.time()",
    '    for e in EVL["I"]:',
    '        if sadece is not None and e["i"] not in sadece:',
    "            continue",
    "        isle(e, now)",
    "        time.sleep(0.15)",
    "        if sadece is None and time.time() - son_sicak >= SICAK_SN:      # tam tarama sırasında sıcak maçlara tekrar bak",
    "            son_sicak = time.time()",
    "            for e2 in [x for x in EVL[\"I\"] if x[\"i\"] in sicak_liste() and x[\"i\"] != e[\"i\"]]:",
    "                isle(e2, int(time.time()))",
] + T[i1 + 1:]
yeni = "\n".join(yeni_tur)
yeni = yeni.replace("    return n_mac, n_esl, n_pin, yeni", '    return S_["mac"], S_["esl"], S_["pin"], S_["yeni"]')
assert 'return S_["mac"]' in yeni
EK = '''SICAK, SICAK_ESIK, SICAK_SURE, SICAK_SN = {}, 0.60, 300, 5   # YAMA-SICAK: değer ≤0.60 Üst çizgisi olan maç 5 dk sıcak · 5 sn'de bir


def sicak_liste():
    now = time.time()
    for k in [k for k, v in SICAK.items() if v < now]:
        SICAK.pop(k, None)
    return set(SICAK)


'''
s = s[:a] + EK + yeni + s[z:]
a2 = "        time.sleep(max(3, TUR_SN - (time.time() - t0)))"
assert s.count(a2) == 1, "calis bekleme satırı yok"
s = s.replace(a2, '''        while True:                                       # YAMA-SICAK: tam taramalar arasında sıcak maçlar 5 sn'de bir
            kalan = TUR_SN - (time.time() - t0)
            if kalan <= 0:
                break
            hs = sicak_liste()
            if hs:
                try:
                    tur(c, sadece=hs)
                except Exception as ex:
                    log("HATA sıcak", type(ex).__name__, str(ex)[:120])
            time.sleep(min(SICAK_SN, max(0.5, TUR_SN - (time.time() - t0))))
        time.sleep(0.5)''')
open(p, "w").write(s)
print("YAMA-SICAK TAMAM")
