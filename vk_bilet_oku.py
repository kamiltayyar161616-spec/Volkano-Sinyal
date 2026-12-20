"""Volkano bilet detayı — SADECE OKUR (yalnızca GetMyTicketDetails çağrılır, bahis gönderen hiçbir fonksiyon çağrılmaz)"""
import sys, json
sys.path.insert(0, "/root/Volkano-Sinyal"); import vk_canli as K
V = K.V
at, _ = V.token()
api, prm = V.env("sport.api.integration"), {"t": V.env("tenant.id")}
for tk in sys.argv[1:]:
    _, z = V._http(api + "api/public/Ticket/GetMyTicketDetails", {"ticketId": tk}, tok=at, params=prm)
    print("=====", tk); print(json.dumps(z, ensure_ascii=False, default=str)[:4000])
