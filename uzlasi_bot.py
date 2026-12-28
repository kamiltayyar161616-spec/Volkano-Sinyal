"""28.12 kullanıcı: Uzlaşı × iddaa sinyallerini Volkano'da GERÇEK PARAYLA oyna (deneme).
Kurallar (kullanıcı seçti): sadece MAÇ SONUCU · iddaa kısma (fark) %20+ · 0.5 € · Volkano oranı en az 1.50 ·
  30 bahis sonuçlanınca ROI eksiyse otomatik DUR (UZLASI_DUR dosyası yazılır).
Ek ayarlar (kullanıcıya bildirildi): sinyal en fazla 120 sn eski olabilir · Volkano reddederse 60 sn boyunca 4 sn arayla tekrar ·
  oran değişikliği kabul YOK · skor değiştiyse oynamaz.
Gerçek para yalnız /root/volkano-bot/UZLASI_CANLI dosyası VARSA; yoksa kuru kayıt (bahis gönderilmez).
Kayıt: /root/volkano-bot/uzlasi_oynanan.jsonl
  python3 uzlasi_bot.py calis   ·   python3 uzlasi_bot.py rapor"""
import json, os, sqlite3, sys, time, traceback
sys.path.insert(0, "/root/Volkano-Sinyal")
import vk_canli as K

V = K.V
DB = "/root/Volkano-Sinyal/data/iddaa_uzlasi.db"
KLASOR = "/root/volkano-bot"
KAYIT = os.path.join(KLASOR, "uzlasi_oynanan.jsonl")
CANLI = os.path.join(KLASOR, "UZLASI_CANLI")
DUR = os.path.join(KLASOR, "UZLASI_DUR")
TUTAR = 0.50
MIN_FARK = 0.20
MIN_ORAN = 1.50
TAZE_SN = 120
RED_SURE, RED_BEKLE = 60, 4
DUR_N = 30


def log(*a):
    print(time.strftime("%d.%m %H:%M:%S"), *a, flush=True)


def _kayitlar():
    L = []
    if os.path.exists(KAYIT):
        for x in open(KAYIT, encoding="utf-8"):
            try:
                L.append(json.loads(x))
            except Exception:
                pass
    return L


def _yaz(x):
    with open(KAYIT, "a", encoding="utf-8") as f:
        f.write(json.dumps(x, ensure_ascii=False) + "\n")


def _paket(r, pz, e, m):
    sec = r["sec"]
    x = ((pz.get("1") or {}).get("") or {}).get(sec.upper())
    if not x:
        return None, "Volkano MS pazarı yok/kapalı"
    if x["od"] < MIN_ORAN:
        return None, f"Volkano oranı {x['od']} < {MIN_ORAN}"
    e, m, b = e or {}, m or {}, x["b"]
    bet = {"BetCode": b.get("bc") or e.get("bc") or m.get("bc"),
           "EventId": next((v for kk in ("ai", "aggregatorId", "id", "mac_id", "event_id") for v in (e.get(kk), m.get(kk)) if v), None),
           "EventStartTime": e.get("sd") or m.get("baslama"), "EventMarketBetBaseline": b.get("bl"), "EventMarketBetId": b.get("id"),
           "EventMarketBetName": b.get("n"), "EventMarketBetPrice": x["od"], "ParticipantId": None,
           "LeagueId": e.get("lei") or m.get("lig_id") or m.get("lig"), "MarketId": "1", "IsFixed": False,
           "SportId": e.get("si") or m.get("spor_id") or 1, "IsLive": True, "MarketName": (x.get("m") or {}).get("n") or "1X2"}
    eksik = [kk for kk in ("BetCode", "EventId", "EventStartTime", "EventMarketBetId", "LeagueId") if not bet.get(kk)]
    if eksik:
        return None, f"kupon alanı eksik: {eksik}"
    if str(b.get("n")).strip().upper() != sec.upper():
        return None, f"yanlış seçenek döndü: {b.get('n')}"
    return {"ActionCreatedDatetime": None, "ActionId": None, "AcceptPriceChanges": False, "ClientFingerprint": None, "Systems": None,
            "Amount": TUTAR, "TicketBets": [bet], "Currency3LetterId": "EUR", "Context": "Sport", "SplitTicket": False}, x["od"]


def oyna(r):
    k = {"mac": r["mac"], "iid": r["iid"], "g1": r["g1"], "g2": r["g2"], "key": r["key"]}
    kay = dict(r, kaynak="uzlaşı MS %20+", tutar=TUTAR, t_islem=int(time.time()), gecikme_sn=int(time.time() - r["t"]))
    son = time.time() + RED_SURE
    deneme, neden = 0, ""
    while True:
        if not K._skor_ayni(k):
            neden = "skor değişti"; break
        pz, e, m = K._vk_betradar(k)
        if not pz:
            neden = "Volkano'da maç bulunamadı"
        else:
            g, o = _paket(r, pz, e, m)
            if not g:
                neden = o
            elif not os.path.exists(CANLI):
                _yaz(dict(kay, durum="kuru", o=o)); log("KURU", r["mac"], r["sec"], f"@{o}", f"(iddaa {r['idd']})"); return
            else:
                if deneme == 0:
                    _yaz(dict(kay, durum="gonderiliyor", o=o))
                ok, sonuc = K._gonder(g); deneme += 1
                if ok:
                    _yaz(dict(kay, durum="oynandi", o=o, deneme=deneme, **sonuc))
                    log("OYNANDI", r["mac"], r["sec"], f"@{o}", f"(iddaa {r['idd']}, uzlaşı adil {r['adil']:.2f})", sonuc.get("son_durum"))
                    return
                neden = f"Volkano ret ({sonuc.get('son_durum')})"
                if sonuc.get("son_durum") == "Beklemede":
                    break                      # çift bahis olmasın
        if time.time() > son:
            break
        time.sleep(RED_BEKLE)
    _yaz(dict(kay, durum="hata" if deneme else "atla", neden=neden, deneme=deneme))
    log("HATA" if deneme else "ATLA", r["mac"], r["sec"], "-", neden)


def _durum(tk, at, api, prm):
    _, z = V._http(api + "api/public/Ticket/GetMyTicketDetails", {"ticketId": tk}, tok=at, params=prm)
    return z if isinstance(z, dict) else {}


def karne(yaz=True):
    B = {j["ticket"]: j for j in _kayitlar() if j.get("durum") == "oynandi" and j.get("ticket")}
    at, _ = V.token(); api, prm = V.env("sport.api.integration"), {"t": V.env("tenant.id")}
    n = kaz = kay = acik = 0; yatan = donen = 0.0; satir = []
    for tk, j in sorted(B.items(), key=lambda z: z[1]["t"]):
        z = _durum(tk, at, api, prm); st = str(z.get("status")).lower()
        amt = float(z.get("amount") or TUTAR); od = z.get("totalOdds") or j.get("o")
        if st in ("won", "paid", "payedout", "paidout", "win"):
            d = float(z.get("netMaxWinAmount") or z.get("maxWinAmount") or amt * float(od or 1)); n += 1; kaz += 1; yatan += amt; donen += d; net = d - amt
        elif st in ("lost", "lose"):
            n += 1; kay += 1; yatan += amt; net = -amt
        elif st in ("cancelled", "canceled", "refunded", "void", "rejected"):
            net = 0.0
        else:
            acik += 1; net = None
        satir.append(f"{time.strftime('%d.%m %H:%M', time.gmtime(j['t'] + 3 * 3600))} {j['mac'][:32]:<33} {j['sec']} @{od} {st:<10} {('%+.2f' % net) if net is not None else '-'}")
    if yaz:
        print("\n".join(satir))
        print(f"\nsonuçlanan {n} (kazanç {kaz}, kayıp {kay}) · açık {acik} · yatan {yatan:.2f} · dönen {donen:.2f} · net {donen - yatan:+.2f} · ROI {(100 * (donen - yatan) / yatan if yatan else 0):+.0f}%")
        print("durum:", "DURDU (UZLASI_DUR)" if os.path.exists(DUR) else ("GERÇEK PARA" if os.path.exists(CANLI) else "KURU (UZLASI_CANLI yok)"))
    return n, yatan, donen


def calis():
    t0 = int(time.time())
    yapilan = {j.get("key") for j in _kayitlar()}
    log("başladı ·", "GERÇEK PARA" if os.path.exists(CANLI) else "KURU", f"· MS · fark≥{MIN_FARK} · {TUTAR} € · oran≥{MIN_ORAN} · {DUR_N} bahiste ROI<0 ise dur")
    son_karne = 0
    while True:
        try:
            if os.path.exists(DUR):
                time.sleep(60); continue
            c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
            R = c.execute("SELECT mid, iid, sec, t, mac, dk, g1, g2, idd, adil, fark FROM s WHERE pazar='MS' AND fark>=? AND t>=?",
                          (MIN_FARK, max(t0 - TAZE_SN, int(time.time()) - TAZE_SN))).fetchall()
            c.close()
            for mid, iid, sec, t, mac, dk, g1, g2, idd, adil, fark in R:
                key = f"uzl|{mid}|{sec}|{g1}-{g2}"
                if key in yapilan or time.time() - t > TAZE_SN:
                    continue
                yapilan.add(key)
                oyna({"key": key, "mid": mid, "iid": iid, "sec": sec, "t": t, "mac": mac, "dk": dk, "g1": g1, "g2": g2, "skor": f"{g1}-{g2}",
                      "idd": idd, "adil": adil, "fark": fark})
            if os.path.exists(CANLI) and time.time() - son_karne > 900:
                son_karne = time.time()
                n, yatan, donen = karne(yaz=False)
                if n >= DUR_N and donen < yatan:
                    open(DUR, "w").write(f"{time.ctime()} · {n} bahis · net {donen - yatan:+.2f}\n")
                    log("DURDU", f"{n} bahis sonuçlandı, net {donen - yatan:+.2f} € (ROI eksi) — UZLASI_DUR yazıldı")
        except Exception:
            traceback.print_exc()
        time.sleep(5)


if __name__ == "__main__":
    {"calis": calis, "rapor": karne}[sys.argv[1] if len(sys.argv) > 1 else "rapor"]()
