"""YAMA26 (23.12 kullanıcı): RED log'u sadece GERÇEK gönderim reddinde yazılır; ret sonrası oran beklenirken (gönderim yok) en fazla 60 sn'de bir.
Davranış değişmez — sadece log (önceden 4 sn'de bir aynı RED satırı: Mansfield 8 ret = 435 satır)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA26" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '''    deneme, neden = 1, ""
    while not ok and'''
assert s.count(a) == 1, "deneme satırı yok"
s = s.replace(a, '''    deneme, neden = 1, ""
    _log_d, _log_t = 0, 0.0   # YAMA26
    while not ok and''')
a = '''        log("RED", f"[{k.get('kaynak')}]", k["mac"], f"Üst {kay['cz']:g} @{kay['o']}", f"- {RED_BEKLE} sn sonra tekrar ({deneme}. ret · {vk_neden}){' · ' + neden if neden else ''}")'''
assert s.count(a) == 1, "RED log satırı yok"
s = s.replace(a, '''        if deneme != _log_d or time.time() - _log_t >= 60:   # YAMA26: aynı ret için oran beklerken 60 sn'de bir
            log("RED" if deneme != _log_d else "BEKLE", f"[{k.get('kaynak')}]", k["mac"], f"Üst {kay['cz']:g} @{kay['o']}", f"- {RED_BEKLE} sn sonra tekrar ({deneme}. ret · {vk_neden}){' · ' + neden if neden else ''}")
            _log_d, _log_t = deneme, time.time()''')
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA26: RED log sadece gerçek retlerde]', 1)
open(p, "w").write(s)
print("YAMA26 OK")
