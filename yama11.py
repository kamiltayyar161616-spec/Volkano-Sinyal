import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/vk_canli.py"
s = open(p).read()
assert "SABIR_SN" not in s, "zaten var"
a = "RED_SURE = 300"
assert s.count(a) == 1, "RED_SURE yok"
s = s.replace(a, "SABIR_SN = 900         # 19.12 kullanıcı: skor değişmediği sürece sinyalden sonra 15 dk vazgeçme\nTAVAN = 1.15           # ... ama oran ilk görülenin %15'inden fazla yükseldiyse oynama (gol gelmedi, ihtimal düştü)\nRED_SURE = 300", 1)
i, j = s.index("def isle(k, canli):"), s.index("def _isle_kol(k, canli):")
YENI = '''def _skor_ayni(k):
    """iddaa skoru (ucuz_bot.db skor tablosu) hâlâ sinyal anındaki gibi mi? Bilinmiyorsa True."""
    try:
        c = sqlite3.connect(f"file:{UDB}?mode=ro", uri=True, timeout=5)
        r = c.execute("SELECT g1, g2 FROM skor WHERE iid=? ORDER BY t DESC LIMIT 1", (k.get("iid"),)).fetchone()
        c.close()
        return r is None or (r[0], r[1]) == (k["g1"], k["g2"])
    except Exception:
        return True


def _sec_tavan(k, tavan):
    """_sec + tavan: aynı çizginin oranı ilk görülenin TAVAN katını aştıysa oynanmaz"""
    g, b, cz, p = _sec(k)
    if g:
        t0 = tavan.setdefault(cz, b["o"])
        if b["o"] > round(t0 * TAVAN, 2):
            return None, f"Üst {cz:g} oran {b['o']} > ilk {t0} ×{TAVAN} (gol gelmedi, ihtimal düştü)", None, None
    return g, b, cz, p


def isle(k, canli):
    k = dict(k, cizgi=k.get("cizgi") or [(k["cz"], k.get("p"))] + ([(k["cz"] + 1, k["yp"])] if k.get("yp") else []))
    kay = {"key": k["key"], "kaynak": k.get("kaynak"), "iid": k.get("iid"), "t": int(time.time()), "mac": k["mac"],
           "skor": f"{k['g1']}-{k['g2']}", "cz": k["cz"], "ana_cz": k["cz"],
           "sanal_oran": k["sanal_oran"], "tutar": TUTAR, "gecikme_sn": int(time.time() - k["t"]), "p": k.get("p"),
           "alt_oran": min_oran(k.get("p"))}
    son, tavan = k["t"] + SABIR_SN, {}                 # 19.12: skor aynı kaldıkça 15 dk bekle (pazar kapalı / oran sınır altı)
    while True:
        g, bilgi, cz, p = _sec_tavan(k, tavan)
        if g or time.time() > son or "eksik" in str(bilgi) or "yanlış" in str(bilgi):
            break
        if not _skor_ayni(k):
            bilgi = f"skor değişti · son durum: {bilgi}"
            break
        time.sleep(5)
    if not g:
        _yaz(dict(kay, durum="atla", neden=bilgi))
        log("ATLA", f"[{k.get('kaynak')}]", k["mac"], f"Üst {k['cz']:g}", "-", bilgi)
        return False
    kay.update(cz=cz, p=p, alt_oran=min_oran(p), yedek=cz != k["cz"], o=bilgi["o"], vk_mac=bilgi["vk_mac"])
    if not canli:
        _yaz(dict(kay, durum="kuru"))
        log("KURU", f"[{k.get('kaynak')}]", k["mac"], "->", bilgi["vk_mac"], f"Üst {cz:g} @{bilgi['o']}", "(yedek)" if kay["yedek"] else "", f"{TUTAR} €")
        return True
    _yaz(dict(kay, durum="gonderiliyor"))           # 19.12: göndermeden ÖNCE kayıt — restart olsa da ikinci kez gitmez
    ok, sonuc = _gonder(g)
    deneme, neden = 1, ""
    while not ok and sonuc.get("son_durum") == "Rejected" and time.time() < son:   # 19.12: skor aynıysa 15 dk vazgeçme
        if not _skor_ayni(k):
            sonuc["vazgec"] = "skor değişti"
            break
        log("RED", f"[{k.get('kaynak')}]", k["mac"], f"Üst {kay['cz']:g} @{kay['o']}", f"- {RED_BEKLE} sn sonra tekrar ({deneme}. ret){' · ' + neden if neden else ''}")
        time.sleep(RED_BEKLE)
        g2, b2, cz2, p2 = _sec_tavan(k, tavan)
        if not g2:
            neden = str(b2)[:90]
            continue
        ok, sonuc = _gonder(g2)
        kay.update(o=b2["o"], cz=cz2, p=p2, alt_oran=min_oran(p2), yedek=cz2 != k["cz"])
        deneme, neden = deneme + 1, ""
    sonuc["deneme"] = deneme
    _yaz(dict(kay, durum="oynandi" if ok else "hata", **sonuc))
    log("OYNANDI" if ok else "HATA", f"[{k.get('kaynak')}]", k["mac"], "->", bilgi["vk_mac"], f"Üst {kay['cz']:g} @{kay['o']}",
        "(yedek)" if kay["yedek"] else "", f"{TUTAR} €", sonuc.get("son_durum"), sonuc.get("durumlar"))
    return ok


'''
s = s[:i] + YENI + s[j:]
open(p, "w").write(s)
print("YAMA11 TAMAM")
