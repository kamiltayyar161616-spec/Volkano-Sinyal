"""YAMA35 (29.12 kullanıcı: "önce kayıt, sinyal neyse bot onu oynamaya çalışsın"):
Volkano'da gol atılmış görünüyorsa (en düşük Üst çizgisi > sinyal çizgisi) bot DAVRANIŞI DEĞİŞMEZ (sinyali denemeye devam eder).
Ek olarak sinyal başına BİR KEZ, Volkano'daki en düşük Üst çizgisinin (= gerçek skor + 0.5) oranı KAYDEDİLİR, oynanmaz:
/root/volkano-bot/gol_sonrasi.jsonl  ·  rapor: python3 gol_sonrasi.py"""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA35" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '''        if _czl and _czl[0] > float(k["cz"]):
            return None, f"Üst {k['cz']:g} yok — Volkano'da gol atılmış görünüyor (Volkano çizgileri: {_czs})"'''
assert s.count(a) == 1, "YAMA31 gol satırı bulunamadı"
b = '''        if _czl and _czl[0] > float(k["cz"]):
            _gol_kayit(k, pz, _czl[0])   # YAMA35: sadece kayıt, bahis yok
            return None, f"Üst {k['cz']:g} yok — Volkano'da gol atılmış görünüyor (Volkano çizgileri: {_czs})"'''
s = s.replace(a, b, 1)
a = "def _skor_ayni(k):"
assert s.count(a) == 1
f = '''_GOL_KAYITLI = set()


def _gol_kayit(k, pz, yeni):
    """YAMA35: gol olmuş görünen sinyalde Volkano'nun skor+0.5 Üst oranını BİR KEZ kaydet (oynanmaz)"""
    try:
        anah = k.get("key") or f"{k.get('iid')}|{k.get('t')}"
        if anah in _GOL_KAYITLI:
            return
        _GOL_KAYITLI.add(anah)
        P = (pz.get("18") or {})
        sec = P.get(f"{yeni:g}") or P.get(str(yeni)) or P.get(str(float(yeni))) or {}
        u = (sec.get("OVER") or {}).get("od") if isinstance(sec.get("OVER"), dict) else sec.get("OVER")
        a_ = (sec.get("UNDER") or {}).get("od") if isinstance(sec.get("UNDER"), dict) else sec.get("UNDER")
        import json as _j
        with open("/root/volkano-bot/gol_sonrasi.jsonl", "a") as fh:
            fh.write(_j.dumps({"t": int(time.time()), "key": anah, "iid": k.get("iid"), "mac": k.get("mac"), "kaynak": k.get("kaynak"),
                               "g1": k.get("g1"), "g2": k.get("g2"), "cz": k.get("cz"), "yeni_cz": yeni, "ust": u, "alt": a_}, ensure_ascii=False) + "\\n")
        log("📝 GOL SONRASI kayıt", k.get("mac"), f"Üst {yeni:g} @{u}", "(oynanmadı)")
    except Exception as e:
        log("gol_kayit hata", repr(e)[:80])


def _skor_ayni(k):'''
s = s.replace(a, f, 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA35: gol sonrası çizgi kaydı]', 1)
open(p, "w").write(s)
print("YAMA35 OK")
