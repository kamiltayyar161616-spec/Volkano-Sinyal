import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/vk_canli.py"
s = open(p).read()
assert "def _pin_adil(" not in s, "zaten var"
i, j = s.index("def _sec_tavan(k, tavan):"), s.index("def isle(k, canli):")
YENI = '''GEC_SN = 60            # 19.12 kullanıcı: sinyalden 60 sn sonrası "geç" — artık sinyal anının ihtimali değil, O ANKİ adil oran geçerli


def _pin_adil(k, cz):
    """ucuz_bot'un yazdığı anlık Pinnacle adil Üst oranı (data/ucuz_adil.json) — skor aynı ve en fazla 90 sn eskiyse"""
    try:
        v = json.load(open(os.path.join(KOK, "data", "ucuz_adil.json"))).get(str(k.get("iid")))
        if v and time.time() - v["t"] <= 90 and v["g"] == [k["g1"], k["g2"]]:
            return v["a"].get(str(float(cz)))
    except Exception:
        pass
    return None


def _sec_tavan(k, tavan):
    """_sec + geç kalınca o anki adil oran: sinyalden 60 sn sonra Volkano oranı, ŞİMDİKİ Pinnacle adil oranının
    vergi sonrası başa başının (1 + (adil-1)/0.88) üstünde olmalı. Pinnacle verisi yoksa eski güvenlik: ilk oranın %15 üstü oynanmaz."""
    g, b, cz, p = _sec(k)
    if not g:
        return g, b, cz, p
    tavan.setdefault(cz, b["o"])
    if time.time() - k["t"] > GEC_SN:
        a = _pin_adil(k, cz)
        if a:
            gerek = round(1 + (a - 1) / (1 - VERGI) + 0.004, 2)
            if b["o"] < gerek:
                return None, f"Üst {cz:g} oran {b['o']} < şimdiki adil {a} (vergi ile {gerek})", None, None
        elif b["o"] > round(tavan[cz] * TAVAN, 2):
            return None, f"Üst {cz:g} oran {b['o']} > ilk {tavan[cz]} ×{TAVAN} (Pinnacle verisi yok)", None, None
    return g, b, cz, p


'''
s = s[:i] + YENI + s[j:]
open(p, "w").write(s)
print("YAMA12 TAMAM")
