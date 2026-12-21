"""Volkano sonuç servisi denemesi — SADECE OKUR: botun bitmiş biletlerinden maç numaralarıyla Results/Sport/{id}"""
import sys, json, requests
sys.path.insert(0, "/root/Volkano-Sinyal"); import vk_canli as K
V = K.V
at, _ = V.token()
api, prm = V.env("sport.api.integration"), {"t": V.env("tenant.id")}
RS = V.env("sport.api.results") + "api/public/Results/Sport/"
B = [json.loads(x) for x in open("/root/volkano-bot/iddaa_oynanan.jsonl")]
B = [j for j in B if j.get("durum") == "oynandi" and j.get("ticket")][-3:]
for j in B:
    _, z = V._http(api + "api/public/Ticket/GetMyTicketDetails", {"ticketId": j["ticket"]}, tok=at, params=prm)
    tb = ((z or {}).get("ticketBets") or [{}])[0]
    d = tb.get("ticketBetDetails") or {}
    print("\n==", j["mac"], "· ticketBetDetails:", d, "· sonuç alanı:", tb.get("eventResultDetails"))
    for ad in ("providerEventId", "eventId"):
        i = d.get(ad)
        if not i:
            continue
        r = requests.get(RS + str(i), timeout=10)
        print(f"   {ad}={i} -> {r.status_code} {r.text[:500]}")
