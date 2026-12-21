"""YAMA21 (21.12 kullanıcı): güç 3+ dakika sınırı 70 -> 85. 70-85 arası VERİ YOK (geçmişte 2 sinyal) -> temkinli alt oran:
düşüş var 1.20 · düşüş yok 1.35 (Volkano geç dakikada +1 gole zaten yüksek oran verir; veri birikince düşürülür)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA21" in s:
    print("zaten uygulanmış"); sys.exit(0)
R = [("            if dk >= 70:                                               # YAMA20: düşüş yok 60-70 açık (1.25)\n",
      "            if dk >= 85:                                               # YAMA21: 85'e kadar\n"),
     ("(1.05 if dus else (1.15 if dk < 60 else 1.25))   # YAMA19/YAMA20",
      "((1.05 if dk < 70 else 1.20) if dus else (1.15 if dk < 60 else 1.25 if dk < 70 else 1.35))   # YAMA19/20/21")]
for a, b in R:
    assert s.count(a) == 1, ("YAMA20 satırı yok", a[:50])
    s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA21: güç3 85. dk\'ya kadar]', 1)
open(p, "w").write(s)
print("YAMA21 OK")
