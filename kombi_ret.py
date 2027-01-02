"""Kombi kuponu neden reddedildi? SADECE OKUR."""
import json, re, subprocess, sys
sys.path[:0] = ["/root", "/root/Volkano-Sinyal"]
import kombi_bot as B, vk_bot as V
at, _ = V.token(); S = [x for x in B.son_hal().values() if x.get("ticket")]
def gez(o, y=""):
    if isinstance(o, dict): [gez(v, f"{y}.{k}") for k, v in o.items() if not re.search("user|player|email|token|phone", k, re.I)]
    elif isinstance(o, list): [gez(v, f"{y}[{i}]") for i, v in enumerate(o)]
    elif o not in (None, "", False, 0) and re.search("status|reason|reject|error|message|odd|price|betname|marketname|code|limit|min|max|match|event.*name", y, re.I): print("   ", y[1:], "=", str(o)[:160])
R = [x for x in S if x["durum"] == "ret"]; print("reddedilen", len(R)); print(subprocess.run("journalctl -u kombi-bot -n 5 --no-pager -o cat | cut -c1-330", shell=True, capture_output=True, text=True).stdout)
for ad, x in [("RET", x) for x in R[-2:]] + [("KABUL (dünkü, karşılaştırma)", x) for x in [x for x in S if x["durum"] == "oynandi"][-1:]]:
    _, z = V._http(V.env("sport.api.integration") + "api/public/Ticket/GetMyTicketDetails", {"ticketId": x["ticket"]}, tok=at, params={"t": V.env("tenant.id")})
    print("\n==", ad, x["no"], x["oran"], x.get("durumlar"), "payin:", json.dumps(x.get("payin"), ensure_ascii=False)[:400]); gez(z)
