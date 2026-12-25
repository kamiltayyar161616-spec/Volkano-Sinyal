"""YAMA30 (25.12 kullanıcı): Volkano kupon durumu hiç dönmezse (None) bot 'OYNANDI' saymasın.
Stade Tunisien 13:12:57: payin 2xx, GetMyTicketDetails 30 sn boyunca durum vermedi -> son=None -> ok=True yazıldı, kupon yoktu.
Yeni: 30 sn sonra 5 sn bekleyip son bir kez sorulur; yine durum yoksa son_durum='Bulunamadi', ok=False ve ret gibi tekrar denenir.
Hâlâ Created/AuthorizationPending ise 'Beklemede', ok=False ama TEKRAR GÖNDERİLMEZ (geç kabul olursa çift bahis olmasın)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA30" in s:
    print("zaten uygulanmış"); sys.exit(0)

a = '    sonuc.update(durumlar=adim, son_durum=son, kabul_oran=(z.get("totalOdds") if isinstance(z, dict) else None))\n    return son not in ("Rejected", "Cancelled"), sonuc'
assert s.count(a) == 1, "_gonder sonu bulunamadı"
b = ('    if not son or son in ("Created", "AuthorizationPending"):   # YAMA30: durum hiç gelmedi -> son bir kez daha sor\n'
     '        time.sleep(5)\n'
     '        _, z = V._http(api + "api/public/Ticket/GetMyTicketDetails", {"ticketId": g["ActionId"]}, tok=at, params=prm)\n'
     '        d2 = z.get("status") if isinstance(z, dict) else None\n'
     '        if d2 != son:\n'
     '            adim.append((round(time.time() - t0, 1), d2))\n'
     '        son = "Bulunamadi" if not d2 else ("Beklemede" if d2 in ("Created", "AuthorizationPending") else d2)   # Beklemede: tekrar gönderilmez (çift bahis olmasın)\n'
     '    sonuc.update(durumlar=adim, son_durum=son, kabul_oran=(z.get("totalOdds") if isinstance(z, dict) else None))\n'
     '    return son not in ("Rejected", "Cancelled", "Bulunamadi", "Beklemede"), sonuc')
s = s.replace(a, b, 1)

a = 'while not ok and (sonuc.get("son_durum") == "Rejected" or'
assert s.count(a) == 1, "tekrar döngüsü bulunamadı"
s = s.replace(a, 'while not ok and (sonuc.get("son_durum") in ("Rejected", "Bulunamadi") or', 1)   # YAMA30

s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA30: durum yoksa oynandı sayma]', 1)
open(p, "w").write(s)
print("YAMA30 OK")
