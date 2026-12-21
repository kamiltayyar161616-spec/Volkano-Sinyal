"""YAMA-KART2 (21.12 kullanıcı): Ucuz 2'li kartlar = botun kuralları. Kartta ne görünüyorsa bot onu oynar.
1) grup2: düşüş var 70'e kadar 1.08 (bot YAMA18), 70+ 'GEÇ'.
2) ikili_yaz: bot güç 2'yi 'iki farklı Üst çizginin İLK sinyali 40 sn içinde' sayar (KUME_SN). Kart ise o an eşik altındaki 2 çizgiyi gösteriyordu
   (Feyenoord/Paris: çizgiler dakikalar arayla geldi -> bot güç 1 saydı, kart '1 GOL' dedi). Artık 40 sn şartı kartta da var.
3) Bot oynamayacaksa (🔴 OYNAMA / GEÇ / 40 sn dışı) kart HİÇ gösterilmez (kullanıcı: riskli sinyaller görünmesin). Geçmiş tablosu değişmez."""
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "YAMA-KART2" not in s, "zaten var"
R = [('''    if dus and dk < 60:
        return ("🟢 1 GOL · düşüş var", "gol", "iddaa düşürdü · +1 %98 (125 sinyal)", 1, 1.08)
    if dus:
        return ("⚡ 1 GOL · düşüş var", "hiz", "60–75' · +1 %95 · +2 %70 (37 sinyal)", 1, 1.20)
''', '''    if dus and dk < 70:                                            # YAMA-KART2: bot YAMA18 ile aynı
        return ("🟢 1 GOL · düşüş var", "gol", "iddaa düşürdü · +1 %98-100 (203 sinyal) · alt oran 1.08", 1, 1.08)
    if dus:
        return ("⚪ GEÇ · dikkate alma", "gec", "70. dk sonrası (+1 %92)", 0, None)
'''),
     ('''    dmin = round(min(rr for _, _, rr in ust_bu), 3)
    _ikili[i] = {''', '''    dmin = round(min(rr for _, _, rr in ust_bu), 3)
    gr = grup2(ilk_dk, dmin, (du or 0) > 0)                        # YAMA-KART2: bot oynamayacaksa kart yok
    T = sorted(t_ for (t_,) in c.execute("SELECT MIN(t) FROM iz WHERE iid=? AND g1=? AND g2=? AND sinyal LIKE 'Üst%' GROUP BY sinyal", (i, g1, g2)))
    if not gr[3] or len(T) < 2 or T[1] - T[0] > 40:
        _ikili.pop(i, None)
        return
    _ikili[i] = {''')]
for a, b in R:
    assert s.count(a) == 1, "yok: " + a[:60]
    s = s.replace(a, b)
s = s.replace('def grup2(dk, dmin, dus):\n', 'def grup2(dk, dmin, dus):   # YAMA-KART2\n', 1)
open(p, "w").write(s)
print("YAMA-KART2 TAMAM")
