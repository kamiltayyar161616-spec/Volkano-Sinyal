"""YAMA40 (30.12, kullanıcı onayı "Yaz yapalım"): canlı bot toplam gol oranını Volkano'nun CANLI AKIŞINDAN alır (vk_akis.py); eski sayfa sadece kupon alanları için.
1) oran + açık/kapalı akıştan  2) kapalıysa beklenir, oran/durum değişince hemen (en erken 1 sn) yeniden bakılır  3) limitler aynı, taze orana uygulanır
4) akış yoksa oynanmaz, beklenir. Tutar, strateji, limitler DEĞİŞMEZ. Önkoşul: vk_akis.py sina GEÇTİ (son 24 saat)."""
import json, os, py_compile, shutil, subprocess, sys, time
K = os.path.dirname(os.path.abspath(__file__)); T = len(sys.argv) < 2
P = "/root/Volkano-Sinyal/vk_canli.py" if T else sys.argv[1]
H = os.path.join(os.path.dirname(P), "vk_akis.py")
s = open(P, encoding="utf-8").read()
if "YAMA40" in s:
    sys.exit("zaten kurulu")
if T:
    try:
        j = json.load(open("/root/vk_akis_sinav.json"))
    except Exception:
        sys.exit("KURULMADI: önce sınav çalışmalı (vk_akis.py sina)")
    if not j["ok"] or time.time() - j["t"] > 86400:
        sys.exit(f"KURULMADI: akış sınavı geçmedi ya da eski {j}")
eksik = []


def deg(a, b, ad):
    global s
    if s.count(a) != 1:
        eksik.append(f"{ad} ({s.count(a)})"); return
    s = s.replace(a, b)


deg("def _bahis(k):\n", '''_AKIS_AI = {}      # YAMA40: sinyal -> Volkano maç id


def _akis_k(k):
    return k.get("key") or f"{k.get('iid')}|{k.get('t')}"


def _akis_pz(pz, e, m, k):
    """YAMA40: pazar 18'i canlı akıştaki taze oran/durumla değiştirir -> (pz, None) ya da (None, neden)"""
    import vk_akis
    vk_akis.basla()
    e, m = e or {}, m or {}
    ai = next((v for kk in ("ai", "aggregatorId", "id", "mac_id", "event_id") for v in (e.get(kk), m.get(kk)) if v), None)
    if not ai:
        return None, "canlı akış: maç numarası yok"
    _AKIS_AI[_akis_k(k)] = ai
    C = vk_akis.cizgiler(ai)
    if C is None:
        return None, "canlı akış bekleniyor"
    eski, yeni = pz.get("18") or {}, {}
    for cz, x in C.items():
        for t, (od, st, _, ham) in x.items():
            p = (eski.get(str(cz)) or {}).get(t.upper()) or {}
            b = {**(p.get("b") or {}), **{a: v for a, v in ham.items() if v is not None}, "od": od, "s": st}
            bc = b.get("bc") or e.get("bc") or m.get("bc")
            yeni.setdefault(str(cz), {})[t.upper()] = {"od": od, "b": b, "m": p.get("m") or {}, "kapali": st != "O" or not od or not bc}
    return dict(pz, **{"18": yeni}), None


def _akis_bekle(k, sn):
    """YAMA40: en çok sn saniye bekler; akışta oran/durum değişirse (en erken 1 sn sonra) hemen döner"""
    import vk_akis
    ai, t0 = _AKIS_AI.get(_akis_k(k)), time.time()
    ilk = vk_akis.iz(ai) if ai else None
    while time.time() - t0 < sn:
        time.sleep(0.2)
        if ai and time.time() - t0 >= 1 and vk_akis.iz(ai) != ilk:
            return


def _bahis(k):
''', "_bahis")
deg('''    x = ((pz.get("18") or {}).get(str(float(k["cz"]))) or {}).get("OVER")
    if not x:   # YAMA31''', '''    pz, _neden = _akis_pz(pz, e, m, k)                 # YAMA40: taze oran canlı akıştan
    if pz is None:
        return None, _neden
    x = ((pz.get("18") or {}).get(str(float(k["cz"]))) or {}).get("OVER")
    if x and x.get("kapali"):
        return None, f"Üst {k['cz']:g} şu an kapalı (canlı akış, son oran {x['od']})"
    if not x:   # YAMA31''', "oran okuma")
deg("        time.sleep(5)\n    if not g:\n", "        _akis_bekle(k, 5)   # YAMA40\n    if not g:\n", "ilk bekleme")
deg("        time.sleep(RED_BEKLE)\n        g2, b2, cz2, p2 =", "        _akis_bekle(k, RED_BEKLE)   # YAMA40\n        g2, b2, cz2, p2 =", "ret bekleme")
deg('if __name__ == "__main__":\n', '''if __name__ == "__main__":
    import vk_akis                                     # YAMA40
    vk_akis.basla()
    threading.Timer(20, lambda: log("AKIŞ", vk_akis.durum())).start()
''', "başlangıç")
if eksik:
    sys.exit("DEĞİŞİKLİK YAPILMADI, bulunamayan parça: " + ", ".join(eksik))
Y = P + ".yama40_deneme"; open(Y, "w", encoding="utf-8").write(s)
try:
    py_compile.compile(Y, doraise=True)
except Exception as ex:
    os.remove(Y); sys.exit(f"KURULMADI, derleme hatası: {ex}")
if T:
    shutil.copy2(P, "/root/vk_canli.yedek40")
shutil.copy(os.path.join(K, "vk_akis.py"), H); os.replace(Y, P)
print("YAMA40 yazıldı · yedek /root/vk_canli.yedek40")
if not T:
    sys.exit(0)
import re
kf = re.search(r'^KABUL_DOSYA\s*=\s*["\'](.+?)["\']', s, re.M)
print("fiyat değişikliğini kabul ayarı:", ("AÇIK" if os.path.exists(kf.group(1)) else "kapalı") if kf else "bilinmiyor", "(dokunulmadı)")
t = time.strftime("%Y-%m-%d %H:%M:%S"); subprocess.run(["systemctl", "restart", "vk-canli"]); time.sleep(28)
dur = subprocess.run(["systemctl", "is-active", "vk-canli"], capture_output=True, text=True).stdout.strip()
J = subprocess.run(["journalctl", "-u", "vk-canli", "--since", t, "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout
if dur != "active" or "Traceback" in J or "AKIŞ bağlı" not in J:
    print(J[-1500:]); shutil.copy2("/root/vk_canli.yedek40", P); subprocess.run(["systemctl", "restart", "vk-canli"])
    sys.exit("SORUN VAR -> eski bot geri yüklendi")
print(J[-900:]); print("TAMAM · bot canlı akışla çalışıyor")
