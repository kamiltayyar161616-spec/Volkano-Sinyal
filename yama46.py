"""YAMA46 (30.12, kullanıcı onayı "Düzelt"): vk_canli.py — yeni kural/sınır YOK.
 7) Aynı maç+skorda bekleyen sinyal, başka kaynaktan gelen sinyali artık engellemez: ikisi de bekler, sınırı önce gelen oynar. Aynı maç+skorda yine tek bahis.
 8) Bot yeniden başlayınca bekleme süresi (30 dk, dk 16-45'te +18) dolmamış, sonuçlanmamış sinyaller kaldığı yerden devam eder (eskiden sadece son 5 dk alınıyordu)."""
import os, py_compile, re, shutil, subprocess, sys, time
F = os.environ.get("F", "/root/Volkano-Sinyal/vk_canli.py"); Y = os.environ.get("Y", "/root/vk_canli.yedek46"); s = open(F, encoding="utf-8").read()
if "YAMA46" in s: sys.exit("zaten kurulu")
BLOK = '''# ---- YAMA46: iki kaynak birlikte bekler, sınırı önce gelen oynar; yeniden başlayınca bekleyenler devam eder
_KILIT46, _GIDEN46, _OYNANAN46 = threading.Lock(), set(), set()


def _oynanan():
    """sonuçlanmış anahtarlar + bahsi duran (maç, skor) çiftleri. Kesin reddedilen bahis, aynı maç+skordaki diğer sinyali engellemez."""
    S, D = set(), {}
    try:
        for x in open(KAYIT):
            try:
                j = json.loads(x)
                S.add(j["key"])
            except Exception:
                continue
            if j.get("iid") is not None:
                d = j.get("durum")
                D[j["key"]] = (("mac", int(j["iid"]), j.get("skor")), d in ("oynandi", "gonderiliyor", "kuru") or (d == "hata" and j.get("son_durum") == "Beklemede"))
    except FileNotFoundError:
        pass
    return S | {ms for ms, var in D.values() if var}


def _gonder46(g, k):
    """aynı maç+skorda aynı anda tek gönderim; biri oynandıysa ikincisi gönderilmez"""
    ms = (int(k.get("iid") or 0), k["g1"], k["g2"])
    while True:
        with _KILIT46:
            if ms in _OYNANAN46:
                return False, {"son_durum": "bu maçta diğer sinyal zaten oynandı", "payin_st": 200}
            if ms not in _GIDEN46:
                _GIDEN46.add(ms)
                break
        time.sleep(0.5)
    ok, sonuc, bitti = False, {}, False
    try:
        ok, sonuc = _gonder(g)
        bitti = True
        return ok, sonuc
    finally:
        with _KILIT46:
            if ok or not bitti or sonuc.get("son_durum") == "Beklemede":
                _OYNANAN46.add(ms)
            _GIDEN46.discard(ms)


def _devam46(canli):
    """açılışta: bekleme süresi dolmamış ve sonuçlanmamış sinyaller"""
    global TAZE_SN, BASLA
    e, L, now = (TAZE_SN, BASLA), [], time.time()
    try:
        TAZE_SN, BASLA = SABIR_SN + 1080, now - SABIR_SN - 1080
        o = _oynanan()
        for f in (_yeni_kuponlar, _ucuz_kuponlar):
            L += [k for k in f(o) if k["t"] + SABIR_SN + (1080 if 15 < (k.get("dk") or 0) <= 45 else 0) > now]
    except Exception as ex:
        log("devam hatası:", repr(ex)[:200])
    finally:
        TAZE_SN, BASLA = e
    for k in L:
        if k["key"] not in ISLEMDE:
            ISLEMDE.add(k["key"])
            log("DEVAM", f"[{k.get('kaynak')}]", k["mac"], f"{k['g1']}-{k['g2']}", f"{int((now - k['t']) / 60)} dk önceki sinyal")
            threading.Thread(target=_isle_kol, args=(k, canli), daemon=True).start()


'''
D = [(r'^def dongu\(canli\):[^\n]*\n', lambda m: BLOK + m[0]),
     (r'^    ok, sonuc = _gonder\(g\)[ \t]*$', lambda m: "    ok, sonuc = _gonder46(g, k)   # YAMA46"),
     (r'^        ok, sonuc = _gonder\(g2\)[ \t]*$', lambda m: "        ok, sonuc = _gonder46(g2, k)   # YAMA46"),
     (r'^( +)if k\["key"\] in ISLEMDE or ms in ISLEMDE:', lambda m: m[1] + 'if k["key"] in ISLEMDE:   # YAMA46'),
     (r'^( +)ISLEMDE\.update\(\(k\["key"\], ms\)\)', lambda m: m[1] + 'ISLEMDE.add(k["key"])   # YAMA46'),
     (r'^    while True:\n(        try:\n            if canli and not os\.path\.exists\(ANAHTAR\):)', lambda m: "    if not canli or os.path.exists(ANAHTAR):\n        _devam46(canli)   # YAMA46\n    while True:\n" + m[1])]
for a, b in D:
    n = len(re.findall(a, s, flags=re.M))
    if n != 1: sys.exit(f"DUR: beklediğim satır {n} kez var, hiçbir şey değişmedi: {a[:50]}")
    s = re.sub(a, b, s, flags=re.M)
shutil.copy2(F, Y); open(F, "w", encoding="utf-8").write(s)
try: py_compile.compile(F, doraise=True)
except Exception as e: shutil.copy2(Y, F); sys.exit(f"derleme hatası, geri alındı: {e}")
if "deneme" in sys.argv: sys.exit("deneme tamam")
t = time.strftime("%Y-%m-%d %H:%M:%S"); subprocess.run(["systemctl", "restart", "vk-canli"]); print("kuruldu, 40 sn kontrol...", flush=True); time.sleep(40)
c = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout
J = c("journalctl", "-u", "vk-canli", "--since", t, "--no-pager", "-o", "cat")
if c("systemctl", "is-active", "vk-canli").strip() != "active" or "Traceback" in J or "AKIŞ bağlı" not in J or "devam hatası" in J or "hata: " in J:
    print(J[-1200:]); shutil.copy2(Y, F); subprocess.run(["systemctl", "restart", "vk-canli"]); sys.exit("SORUN VAR -> eski bot geri yüklendi")
print("\n".join(x[:200] for x in J[-1500:].split("\n"))); print("TAMAM · yedek", Y)
