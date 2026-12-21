"""YAMA20 (21.12 kullanıcı): güç 3+ düşüş yok 60-70. dk açıldı, alt oran 1.25 (geçmiş 7/8; 1.25'te vergili başa baş %82)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA20" in s:
    print("zaten uygulanmış"); sys.exit(0)
R = [("            if dk >= 70 or (not dus and dk >= 60):                    # YAMA19: düşüş yok 60+ oynanmaz\n",
      "            if dk >= 70:                                               # YAMA20: düşüş yok 60-70 açık (1.25)\n"),
     ("(1.05 if dus else 1.15)   # YAMA19", "(1.05 if dus else (1.15 if dk < 60 else 1.25))   # YAMA19/YAMA20")]
for a, b in R:
    assert s.count(a) == 1, ("YAMA19 satırı yok", a[:50])
    s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA20: düşüş yok 60-70 1.25]', 1)
open(p, "w").write(s)
print("YAMA20 OK")
