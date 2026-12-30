"""SADECE OKUR. Volkano oranını iki yoldan karşılaştırır (futbol + basketbol canlı):  python3 /root/vk_bayat.py
  SAYFA = Offer/GetEventMarkets (botların okuduğu yer) · SOKET = Volkano sitesinin kendi canlı akışı (SB_EM/EM)
En çok 12 futbol + 6 basketbol maçı, 3 dakika, 15 sn'de bir okuma."""
import json, sys, threading, time
from datetime import datetime, timezone
from statistics import mean, median
sys.path.insert(0, "/root/Volkano-Sinyal")
import websocket
import iyms_kars as IK, vk_canli_skor as SK
v, _ = IK._vk_fx()
MAC = {}
for sid, ad, n in ((1, "FUTBOL", 12), (2, "BASKET", 6)):
    F = (v.get("Offer/GetFixtures", [("sportId", sid), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
    if sid == 1:
        from collections import Counter
        print("canlı fikstür (spor no: maç):", dict(Counter(str(f.get("si")) for f in F)))
    for f in [f for f in F if str(f.get("si")) == str(sid) and f.get("s") == "InProgress"][:n]:
        P = f.get("p") or []
        MAC[f["ai"]] = (ad, " - ".join((x.get("n") or x.get("name") or "?") if isinstance(x, dict) else str(x) for x in P)[:34])
print("izlenen:", {a: sum(1 for x in MAC.values() if x[0] == a) for a in ("FUTBOL", "BASKET")})
if not any(a == "FUTBOL" for a, _ in MAC.values()):
    print("ŞU AN CANLI FUTBOL YOK — futbol sonucu için akşam tekrar çalıştır")
if not MAC:
    sys.exit()
durum = {"em": 0, "hata": None}


def soket():
    try:
        ng = SK._negotiate(); tok = ng.get("connectionToken") or ng.get("connectionId")
        ws = websocket.create_connection(SK.HUB.replace("https://", "wss://") + f"?id={tok}", timeout=30, header=[f"User-Agent: {SK.UA}"], origin="https://m.volcanobet.me")
        ws.send(json.dumps({"protocol": "json", "version": 1}) + SK.RS); SK._gonder(ws, "SubscribeToDefault", [], 0)
        SK._gonder(ws, "SB_EM", [{"events": [{"eventId": i, "marketIds": ["18", "225"] if a == "BASKET" else ["1", "18"]} for i, (a, _) in MAC.items()], "clientType": SK.CLIENT, "lang": SK.LANG}], 1)
        ws.settimeout(5); ping = time.time()
        while True:
            if time.time() - ping > 15:
                ping = time.time(); ws.send(json.dumps({"type": 6}) + SK.RS)
            try:
                ham = ws.recv()
            except websocket.WebSocketTimeoutException:
                continue
            for p in ham.split(SK.RS):
                if not p.strip():
                    continue
                m = json.loads(p)
                if m.get("type") == 1 and m.get("target") == "EM":
                    durum["em"] += 1
                    for a in m.get("arguments") or []:
                        SK._oran_isle(a)
                elif m.get("type") == 3:
                    r = m.get("result"); r = json.loads(r) if isinstance(r, str) else r
                    if m.get("error"):
                        durum["hata"] = str(m["error"])[:150]
                    for o in (r or {}).get("e") or [] if isinstance(r, dict) else []:
                        if isinstance(o, dict) and "m" in o:
                            SK._oran_isle(o)
    except Exception as e:
        durum["hata"] = repr(e)[:150]


def ana(B, mid):
    T = {}
    for (m, bid, bl), (od, s) in B.items():
        if m == mid and bid in ("over", "under") and bl and od:
            T.setdefault(float(bl), {})[bid] = float(od)
    T = {L: x for L, x in T.items() if len(x) == 2}
    return min(T, key=lambda L: abs(T[L]["over"] - T[L]["under"])) if T else None


threading.Thread(target=soket, daemon=True).start(); time.sleep(8)
YAS, FARK, ORANF, KAPALI = {}, {}, {}, {}
ILK = {}
bit = time.time() + 180
while time.time() < bit:
    t0 = time.time()
    for i, (a, ad) in MAC.items():
        try:
            d = v.get("Offer/GetEventMarkets", [("eventIds", i), ("dpId", v.DP_ID)])
        except Exception as e:
            print("sayfa hata", repr(e)[:80]); continue
        e = d[0] if isinstance(d, list) and d else (d or {})
        if e.get("a"):
            YAS.setdefault(a, []).append(time.time() - datetime.fromisoformat(e["a"][:19]).replace(tzinfo=timezone.utc).timestamp())
        S = {(str(m.get("id")), str(b.get("id")), str(b.get("bl") or "")): (b.get("od"), b.get("s")) for m in e.get("m") or [] for b in m.get("b") or []}
        with SK._lock:
            C = dict((SK.ORAN.get(i) or {}).get("b") or {})
        if not C or not S:
            continue
        mid = "225" if a == "BASKET" else "18"
        x, y = ana(S, mid), ana(C, mid)
        if x is not None and y is not None:
            FARK.setdefault(a, []).append(abs(x - y))
        for k in S:
            if k[0] == mid and k in C and S[k][0] and C[k][0]:
                ORANF.setdefault(a, []).append(abs(float(S[k][0]) / float(C[k][0]) - 1))
            if k[0] == mid and S[k][1] == "O" and S[k][0]:
                KAPALI.setdefault(a, []).append(k not in C or C[k][1] != "O")
        ILK[i] = (a, ad, x, y, round(YAS[a][-1]) if YAS.get(a) else None)
        time.sleep(0.15)
    time.sleep(max(0, 15 - (time.time() - t0)))
print("soket mesajı", durum["em"], "· hata", durum["hata"], "\n")
yz = lambda L: 100 * sum(L) / len(L)
for a in ("FUTBOL", "BASKET"):
    if YAS.get(a):
        print(f"{a}: SAYFA yaşı ortalama {mean(YAS[a]):.0f} sn · ortanca {median(YAS[a]):.0f} · en çok {max(YAS[a]):.0f} · 30 sn'den eski %{yz([y > 30 for y in YAS[a]]):.0f}")
    print(f"   {a}: karşılaştırılabilen maç {sum(1 for i in ILK.values() if i[0] == a and i[2] is not None and i[3] is not None)}")
    if FARK.get(a):
        print(f"   ana toplam çizgisi soketten farklı: %{yz([f > 0 for f in FARK[a]]):.0f} (ortalama fark {mean(FARK[a]):.2f})")
    if ORANF.get(a):
        print(f"   aynı bahsin oranı %3'ten fazla farklı: %{yz([f > .03 for f in ORANF[a]]):.0f}")
    if KAPALI.get(a):
        print(f"   sayfada AÇIK görünen ama sokette kapalı/yok: %{yz(KAPALI[a]):.0f}")
print("\nson okuma: maç · sayfa ana çizgi / soket ana çizgi · sayfa yaşı (sn)")
for a, ad, x, y, s in ILK.values():
    print(f"  {a} {ad:34} {x} / {y} · {s}")
