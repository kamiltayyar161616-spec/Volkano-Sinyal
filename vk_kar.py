"""BOTUN Volkano bahisleri kâr/zarar — SADECE OKUR (GetMyTicketDetails). Manuel kuponlar sayılmaz: yalnız botun kaydındaki (iddaa_oynanan.jsonl) biletler.
Kullanım: python3 vk_kar.py [GG.AA]   (varsayılan: dün 00:00'dan şimdiye, Türkiye saati) · python3 vk_kar.py tum = başından beri"""
import sys, json, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
sys.path.insert(0, "/root/Volkano-Sinyal"); import vk_canli as K
V = K.V
TR = timezone(timedelta(hours=3))
if len(sys.argv) > 1 and sys.argv[1] == "tum":   # 30.12: botun başından beri
    bas = datetime(2026, 12, 1, tzinfo=TR); bit = datetime.now(TR) + timedelta(minutes=1)
elif len(sys.argv) > 1:
    g, a = map(int, sys.argv[1].split("."))
    bas = datetime(datetime.now(TR).year, a, g, tzinfo=TR); bit = bas + timedelta(days=1)
else:
    bas = (datetime.now(TR) - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0); bit = datetime.now(TR) + timedelta(hours=1)
B = {}
for x in open("/root/volkano-bot/iddaa_oynanan.jsonl"):
    j = json.loads(x)
    if j.get("durum") == "oynandi" and j.get("ticket") and bas.timestamp() <= j.get("t", 0) < bit.timestamp():
        B[j["ticket"]] = j
at, _ = V.token()
api, prm = V.env("sport.api.integration"), {"t": V.env("tenant.id")}
G = defaultdict(lambda: {"n": 0, "kaz": 0, "kay": 0, "acik": 0, "yatan": 0.0, "donen": 0.0})
print(f"{bas:%d.%m %H:%M} – {bit:%d.%m %H:%M} · botun oynadığı bilet {len(B)}\n")
print(f"{'saat':<6}{'maç':<34}{'kaynak':<22}{'skor':<6}{'bahis':<10}{'oran':>6}  {'durum':<12}{'net':>7}")
for tk, j in sorted(B.items(), key=lambda z: z[1]["t"]):
    _, z = V._http(api + "api/public/Ticket/GetMyTicketDetails", {"ticketId": tk}, tok=at, params=prm)
    z = z if isinstance(z, dict) else {}
    st = str(z.get("status"))
    amt = float(z.get("amount") or j.get("tutar") or 0.5)
    od = z.get("totalOdds") or j.get("kabul_oran") or j.get("o")
    k = (j.get("kaynak") or "?").split(" düşüş")[0].split(" HIZLI")[0].split(" GOLLÜ")[0]
    g = G[k]; g["n"] += 1; g["yatan"] += amt
    if st.lower() in ("won", "paid", "payedout", "paidout", "win"):
        don = float(z.get("netMaxWinAmount") or z.get("maxWinAmount") or amt * float(od or 1))
        g["kaz"] += 1; g["donen"] += don; net = don - amt
    elif st.lower() in ("lost", "lose"):
        g["kay"] += 1; net = -amt
    elif st.lower() in ("cancelled", "canceled", "refunded", "void", "rejected"):
        g["donen"] += amt; net = 0.0
    else:
        g["acik"] += 1; g["yatan"] -= amt; net = None
    print(f"{datetime.fromtimestamp(j['t'], TR):%H:%M} {j['mac'][:33]:<34}{k[:21]:<22}{j.get('skor',''):<6}Üst {j.get('cz'):<6}{(od or 0):>6.2f}  {st[:11]:<12}{(f'{net:+.2f}' if net is not None else '-'):>7}")
print(f"\n{'kaynak':<24}{'bahis':>6}{'kazan':>7}{'kayıp':>7}{'açık':>6}{'yatan':>8}{'dönen':>8}{'net':>8}{'ROI':>7}")
T = {"n": 0, "kaz": 0, "kay": 0, "acik": 0, "yatan": 0.0, "donen": 0.0}
for k, g in sorted(G.items()):
    for a in T: T[a] += g[a]
    net = g["donen"] - g["yatan"]
    print(f"{k[:23]:<24}{g['n']:>6}{g['kaz']:>7}{g['kay']:>7}{g['acik']:>6}{g['yatan']:>8.2f}{g['donen']:>8.2f}{net:>+8.2f}{(100*net/g['yatan'] if g['yatan'] else 0):>6.0f}%")
net = T["donen"] - T["yatan"]
print(f"{'TOPLAM':<24}{T['n']:>6}{T['kaz']:>7}{T['kay']:>7}{T['acik']:>6}{T['yatan']:>8.2f}{T['donen']:>8.2f}{net:>+8.2f}{(100*net/T['yatan'] if T['yatan'] else 0):>6.0f}%")
print("\n(net: Volkano'nun vergi sonrası ödemesi; açık bahisler toplamda sayılmaz)")
