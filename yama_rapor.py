import re, sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/durum_rapor.py"
s = open(p).read()
if '"vk_bot"' in s:
    print("zaten var"); sys.exit(0)
m = re.search(r'^([ \t]+)"iyv_yama": _guvenli\(', s, flags=re.M)
assert m, "iyv_yama satırı yok"
s = s[:m.start()] + f'{m.group(1)}"vk_bot": _guvenli(lambda: __import__("vk_rapor").rapor()),   # 19.12: Volkano botu + kaçan sinyaller\n' + s[m.start():]
open(p, "w").write(s)
print("YAMA-RAPOR TAMAM")
