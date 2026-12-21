"""YAMA25 (21.12 kullanıcı): gönderim ANINDA gelen hata (payin 2xx değil: pazar kilitli / oran değişti / 'Placing bet failed')
da 'Rejected' gibi tekrar denenir (önceden tek denemede vazgeçiyordu). Volkano'nun hata metni RED log'una yazılır."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA25" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = 'while not ok and sonuc.get("son_durum") == "Rejected" and time.time() < son and deneme < RED_MAX:'
b = 'while not ok and (sonuc.get("son_durum") == "Rejected" or not (200 <= (sonuc.get("payin_st") or 0) < 300)) and time.time() < son and deneme < RED_MAX:   # YAMA25'
assert s.count(a) == 1, "döngü satırı yok"
s = s.replace(a, b)
a = '''        log("RED", f"[{k.get('kaynak')}]", k["mac"], f"Üst {kay['cz']:g} @{kay['o']}", f"- {RED_BEKLE} sn sonra tekrar ({deneme}. ret){' · ' + neden if neden else ''}")'''
b = '''        vk_neden = sonuc.get("son_durum") or f"payin {sonuc.get('payin_st')}: {str(sonuc.get('payin'))[:120]}"   # YAMA25
        log("RED", f"[{k.get('kaynak')}]", k["mac"], f"Üst {kay['cz']:g} @{kay['o']}", f"- {RED_BEKLE} sn sonra tekrar ({deneme}. ret · {vk_neden}){' · ' + neden if neden else ''}")'''
assert s.count(a) == 1, "RED log satırı yok"
s = s.replace(a, b)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA25: gönderim hatası da tekrar denenir]', 1)
open(p, "w").write(s)
print("YAMA25 OK")
