"""YAMA-CS-TAKIP (29.12 kullanıcı onayı): ARB İY·Skor > Doğru Skor karnesine İLERİYE DÖNÜK 'Takip' satırları.
Sadece 29.12 02:20 TR'den sonra başlayan maçlar · kapanış (maç öncesi son okuma), pazarda ≥100 € (mevcut kural):
  🎯 Takip: 1. skor OHW      (en çok para giren skor 'Any Other Home Win' = ev sahibi 4+ gol atıp kazanır)
  🎯 Takip: 1. skor 1-1
  🎯 Takip: 1. skor 1-2
  🎯 Takip: 5–20 bin € pazar, ilk 3 skor (skor başına 1 birim)
Kural değişmeden 200 maç sonra karar. Mevcut karne satırlarına dokunmaz; sadece kayıt, bahis yok."""
import sys
p = "/root/Volkano-Sinyal/arb_ek.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "TAKIP_T0" in s:
    print("zaten uygulanmış"); sys.exit(0)

a = 'MIN_FARK = 0.10\n'
assert s.count(a) == 1, "MIN_FARK yok"
s = s.replace(a, a + '''TAKIP_T0 = datetime(2026, 12, 28, 23, 20, tzinfo=timezone.utc).timestamp()   # YAMA-CS-TAKIP: 29.12 02:20 TR sonrası maçlar
TAKIP_AD = (("t_OHW", "🎯 Takip: 1. skor OHW (ev 4+ gol kazanır)"), ("t_1-1", "🎯 Takip: 1. skor 1-1"), ("t_1-2", "🎯 Takip: 1. skor 1-2"),
            ("t_5k", "🎯 Takip: 5–20 bin € pazar, ilk 3 skor (skor başına)"))
''', 1)

a = '                    zf = max(Rk, key=lambda z: z["fark"])\n'
assert s.count(a) == 1, "zf satırı yok"
s = s.replace(a, '''                    if alt == "cs" and k.timestamp() >= TAKIP_T0:             # YAMA-CS-TAKIP
                        Rs = sorted([z for z in Rk if z["para"] > 0], key=lambda z: -z["para"])
                        if Rs and Rs[0]["sec"] in ("OHW", "1-1", "1-2"):
                            KR.setdefault("t_" + Rs[0]["sec"], []).append((tuttu(alt, Rs[0]["sec"], r), Rs[0]["oran"], Rs[0]["ih"]))
                        if 5000 <= tpk < 20000 and len(Rs) >= 3:
                            for z3 in Rs[:3]:
                                KR.setdefault("t_5k", []).append((tuttu(alt, z3["sec"], r), z3["oran"], z3["ih"]))
''' + a, 1)

a = '    for ad, X in (("En çok para giren seçenek", KR["top"]), (f"Para − ihtimal en büyük (+{int(100 * MIN_FARK)}p)", KR["fark"])):\n'
assert s.count(a) == 1, "karne döngüsü yok"
s = s.replace(a, '    for ad, X in (("En çok para giren seçenek", KR["top"]), (f"Para − ihtimal en büyük (+{int(100 * MIN_FARK)}p)", KR["fark"])) + \\\n'
                 '            tuple((ad_, KR.get(k_, [])) for k_, ad_ in TAKIP_AD if alt == "cs"):   # YAMA-CS-TAKIP\n', 1)
open(p, "w").write(s)
print("YAMA-CS-TAKIP OK")
