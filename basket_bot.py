"""SAHA BASKET v2 (20.12 kullanıcı): iddaa'daki CANLI basket maçları — SADECE KAYIT (bahis yok).
Canlı iddaa pazarları: 140 maç toplamı · 615 ev toplamı · 616 dep toplamı · 64 yarı toplamı (Alt/Üst).
Volkano aynı maç (Betradar kimliği: iddaa bri = Volkano ed) · Volkano toplam merdiveni (225 + 18) ve takım toplamları (227/228) -> marjı
ayıklanmış ADİL ihtimal. Değer = iddaa oranı × Volkano adil ihtimali (iddaa'nın normal ~%28 payıyla ~0.78).
SİNYAL türleri:
  ucuz   : iddaa bir Alt/Üst tarafını değer ≤ 0.66 verir (futboldaki Ucuz A/Ü gibi) · güç = aynı anda ucuzlayan pazar sayısı
  barem  : ana barem ≤75 sn'de maç toplamı ≥4 / takım-yarı ≥3 sayı oynar · güç = birlikte oynayan pazar sayısı
ucuz sinyal SADECE skor ≥60 sn dururken (çeyrek/devre arası, mola) ve 2 tur üst üste ucuzsa verilir.
Her sinyalde Volkano'nun aynı taraf için barem ve ±1/±2 barem oranları saklanır (Volkano'da hangisi kazandırırdı).
Maç canlı listeden çıkınca son görülen skorla sonuçlanır. Veri data/basket.db · özet data/basket_ozet.json (SAHA /basket)."""
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
import ucuz_bot as U  # noqa: E402  iddaa oturumu (U.SI)

DB = os.path.join(KOK, "data", "basket.db")
OZET = os.path.join(KOK, "data", "basket_ozet.json")
EVENTS = "https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true"
DETAY = "https://sportsbookv2.iddaa.com/sportsbook/event/{}"
TR = timezone(timedelta(hours=3))
TUR_SN = 15
PAZAR = {140: ("Maç toplamı", 4.0, "t"), 615: ("Ev toplamı", 3.0, "1"), 616: ("Dep toplamı", 3.0, "2"), 64: ("Yarı toplamı", 3.0, None)}
VK_PAZAR = {"t": ("225", "18"), "1": ("227",), "2": ("228",)}
ESIK_D = 0.66
BAREM_AKTIF = False   # 20.12 kullanıcı: barem sinyali kapalı (95 sinyal %40, ROI -%21)
ADAY_SN = 25       # 22.12 kullanıcı: "60 sn fazla değil mi" — 25..60 sn duruşta ucuz Alt adayları ayrı kaydedilir (bahis YOK), sonra karşılaştırılır
ADAY = {}          # iid -> kaydedilen duruşun başlangıcı (her duruşta en fazla 1 aday)
SABIT_SN = 60      # skor en az bu kadar değişmemiş olmalı (çeyrek/devre arası, mola, serbest atış dışı duraklama)
SKOR, ONCE, ONCEKI = {}, {}, {}  # ONCEKI: iid -> (se, sd, {st: (barem, Alt, Üst)}) bir önceki tur
ANI_ESIK = {140: 1.5, 615: 1.0, 616: 1.0, 64: 1.0}   # iddaa GERÇEK çizgisi tek turda bu kadar oynarsa
TAKIP = {}         # sinyal id -> (iid, t0, k, {saniye: Volkano çizgisi})
TAKIP_SN = (15, 30, 60, 120)  # iid -> (se, sd, değişme anı) · iid -> önceki turda ucuz olan {(st, L, taraf)}
PENCERE, TEKRAR, BITTI_SN = 75, 120, 600
H, SON_SIN, VK = {}, {}, {"t": 0, "ed": {}}
LIG = {"t": 0, "ad": {}}


def lig_ad(ci):
    """iddaa lig numarası -> "BE · Belçika Erkekler 1. Ligi" (saatlik önbellek)"""
    if time.time() - LIG["t"] > 3600 or (ci and ci not in LIG["ad"] and time.time() - LIG["t"] > 300):
        try:
            L = U.SI.get("https://sportsbookv2.iddaa.com/sportsbook/competitions?st=2", timeout=15).json().get("data") or []
            LIG["ad"] = {x.get("i"): (x.get("n") or x.get("sn") or "") for x in L}
        except Exception as ex:
            log("lig listesi okunamadı", repr(ex)[:100])
        LIG["t"] = time.time()
    return LIG["ad"].get(ci, "")


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS olay (iid INTEGER PRIMARY KEY, mac TEXT, lig TEXT, ilk_t INTEGER, son_t INTEGER, se INTEGER, sd INTEGER, sc TEXT, bitti INTEGER DEFAULT 0)")
    if "bri" not in [r[1] for r in c.execute("PRAGMA table_info(olay)")]:
        c.execute("ALTER TABLE olay ADD COLUMN bri TEXT")              # 21.12: Volkano sonuç servisi (sr:match:{bri})
    c.execute("CREATE TABLE IF NOT EXISTS an (iid INTEGER, t INTEGER, se INTEGER, sd INTEGER, dk TEXT, ana TEXT, merdiven TEXT)")
    c.execute("CREATE INDEX IF NOT EXISTS an_i ON an (iid, t)")
    c.execute("""CREATE TABLE IF NOT EXISTS sinyal (id INTEGER PRIMARY KEY AUTOINCREMENT, iid INTEGER, t INTEGER, mac TEXT, lig TEXT, dk TEXT,
                 se INTEGER, sd INTEGER, yon TEXT, guc INTEGER, ana_eski REAL, ana_yeni REAL, delta REAL, puan_pencere INTEGER, js TEXT,
                 son_se INTEGER, son_sd INTEGER, sonuc_t INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS bahis (id INTEGER PRIMARY KEY AUTOINCREMENT, t INTEGER, iid INTEGER, mac TEXT, tip TEXT, taraf TEXT,
                 pazar INTEGER, cizgi REAL, ceyrek INTEGER, durus TEXT, se INTEGER, sd INTEGER, oran REAL, kabul REAL, durum TEXT, neden TEXT, ticket TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS aday (id INTEGER PRIMARY KEY AUTOINCREMENT, iid INTEGER, t INTEGER, mac TEXT, lig TEXT, ceyrek INTEGER,
                 sabit INTEGER, se INTEGER, sd INTEGER, pazar INTEGER, taraf TEXT, cizgi REAL, oran REAL, deger REAL, vk_taze TEXT,
                 son_se INTEGER, son_sd INTEGER, kesin INTEGER)""")   # 22.12: skor ADAY_SN..SABIT_SN sn duruyorken ucuz Alt — SADECE KAYIT, bahis yok
    var = [r[1] for r in c.execute("PRAGMA table_info(sinyal)")]
    for k, tip in (("tip", "TEXT"), ("pazar", "INTEGER"), ("taraf", "TEXT"), ("cizgi", "REAL"), ("oran", "REAL"), ("deger", "REAL"), ("vk", "TEXT"), ("takip", "TEXT"), ("fark", "REAL"), ("kesin", "INTEGER"), ("vk_taze", "TEXT")):
        if k not in var:
            c.execute(f"ALTER TABLE sinyal ADD COLUMN {k} {tip}")
    return c


def num(x):
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None


def iddaa_pazar(d):
    """{st: [(barem, Alt, Üst), ...]} sadece açık (s=1) Alt/Üst pazarları"""
    P = {}
    for m in d.get("m", []) or []:
        st = m.get("st")
        if st not in PAZAR or m.get("s") != 1:
            continue
        L = num(m.get("sov"))
        o = {str(x.get("n")).strip(): num(x.get("odd")) for x in (m.get("o") or [])}
        if L is not None and o.get("Alt") and o.get("Üst"):
            P.setdefault(st, []).append((L, o["Alt"], o["Üst"]))
    return P


def vk_yukle():
    """Volkano canlı basket: Betradar ed -> {'t'|'1'|'2': {barem: (under, over)}}  (60 sn önbellek)"""
    if time.time() - VK["t"] < 15:
        return VK["ed"]
    try:
        import iyms_kars as IK
        v, _ = IK._vk_fx()
        F = (v.get("Offer/GetFixtures", [("sportId", 3), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
        ai2ed = {}
        for f in F:
            for x in f.get("v") or []:
                if str(x.get("pn")).lower() == "betradar":
                    ai2ed[f.get("ai")] = str(x.get("ed"))
                    VK.setdefault("fx", {})[str(x.get("ed"))] = f
        S = v.get("Offer/GetSnapshotEventMarkets", [("sportId", 3), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or []
        out = {}
        for x in S if isinstance(S, list) else []:
            ed = ai2ed.get(x.get("e"))
            if not ed:
                continue
            Z = {}
            for m in x.get("m") or []:
                for k, ids in VK_PAZAR.items():
                    if str(m.get("id")) in ids:
                        for b in m.get("b") or []:
                            L, od = num(b.get("bl")), num(b.get("od"))
                            yid = str(b.get("id")).lower()
                            if L is None or not od or yid not in ("under", "over"):
                                continue
                            z = Z.setdefault(k, {}).setdefault(L, [None, None])
                            z[0 if yid == "under" else 1] = od
            out[ed] = {k: {L: tuple(v_) for L, v_ in z.items() if v_[0] and v_[1]} for k, z in Z.items()}
        VK.update(t=time.time(), ed=out)
    except Exception as ex:
        log("Volkano basket okunamadı", repr(ex)[:150])
        VK["t"] = time.time()
    return VK["ed"]


def p_ust(mer, L):
    """Volkano merdiveninden L baremi için marjsız Üst ihtimali (yoksa en yakın iki baremden doğrusal)"""
    if not mer:
        return None
    def pu(x):
        u, o = mer[x]
        return (1 / o) / (1 / o + 1 / u)
    if L in mer:
        return pu(L)
    alt = [x for x in mer if x < L]
    ust = [x for x in mer if x > L]
    if alt and ust:
        a, b = max(alt), min(ust)
        if b - a <= 4:
            return pu(a) + (pu(b) - pu(a)) * (L - a) / (b - a)
    return None


EGIM = {"t": 0.035, "1": 0.05, "2": 0.05, None: 0.05}   # tek barem varsa: 1 sayı ≈ bu kadar ihtimal


def medyan(cift, k=None):
    """[(barem, Alt, Üst), ...] -> Alt/Üst'ün tam %50 olduğu GERÇEK çizgi (marjsız, baremler arası doğrusal)"""
    P = sorted((L, (1 / u) / (1 / u + 1 / a)) for L, a, u in cift if a and u)
    if not P:
        return None
    for (L1, p1), (L2, p2) in zip(P, P[1:]):
        if (p1 - 0.5) * (p2 - 0.5) <= 0 and p1 != p2 and L2 - L1 <= 6:
            return round(L1 + (p1 - 0.5) * (L2 - L1) / (p1 - p2), 1)
    L, p = min(P, key=lambda x: abs(x[1] - 0.5))
    return round(L + (p - 0.5) / EGIM.get(k, 0.05), 1)


def vk_medyan(mer, k):
    return medyan([(L, u_, o) for L, (u_, o) in mer.items()], k) if mer else None


def vk_ana(mer, m):
    """Volkano'da gerçek çizgiye en yakın barem"""
    return min(mer, key=lambda L: abs(L - m)) if mer and m is not None else None


def vk_oranlar(mer, L, taraf):
    """Volkano'da aynı taraf için barem, ±1, ±2 oranları"""
    i = 1 if taraf == "Üst" else 0
    return {f"{d:+d}": [L + d, mer[L + d][i]] for d in (-2, -1, 0, 1, 2) if mer and (L + d) in mer}


# ───────────── BAHİS (20.12 kullanıcı: "sadece + olanlarla başlayalım, yarına kadar deneyelim") ─────────────
# Zamanlama analizi (42 maç): Ucuz sinyali, Ç3 ve Ç4, mola / çeyrek arası (ikisi de artıda). Devre arası (⏸300+) hiç oynanmaz. Volkano'da: aynı barem, aynı taraf.
# Gerçek para YALNIZ /root/volkano-bot/CANLI_BASKET dosyası varsa; yoksa KURU (log + kayıt, gönderim yok).
KURAL = {("ucuz", "Alt", "mola"): {3, 4}, ("ucuz", "Alt", "arasi"): {3, 4},     # 20.12 kullanıcı: SADECE Ucuz, SADECE Ç3 + Ç4
         ("ucuz", "Üst", "mola"): {3, 4}, ("ucuz", "Üst", "arasi"): {3, 4}}
B_TUTAR, B_MIN_ORAN, B_DENEME = 0.50, 1.50, 3   # 21.12: +3 barem Alt, alt oran 1.50
B_BAREM_EK = 3   # 21.12 kullanıcı: Alt sinyaline Volkano'da 3 sayı YUKARI barem (156.5 Alt sinyali -> 159.5 Alt)
B_SABIR = 180        # 21.12 kullanıcı: onaylanmayan / pazar kapalı bahis, skor değişmediği sürece 3 dk boyunca 4 sn'de bir tekrar
B_DEGER_ALT = 0.50
BAHIS_AKTIF = True    # 21.12 kullanıcı: Ucuz ALT +3 barem ile açıldı (gerçek para yine CANLI_BASKET dosyasıyla)   # 20.12: değer bunun altı/eşiti oynanmaz
B_ANAHTAR = "/root/volkano-bot/CANLI_BASKET"
VK_MID = {140: ("225", "18"), 615: ("227",), 616: ("228",)}
_BOYNANAN, _BDURUS = set(), set()
B_KAPALI_DURUS = {"arasi"}


def durus(sabit):
    return "oyun" if sabit < SABIT_SN else "mola" if sabit < 100 else "arasi" if sabit < 300 else "devre"


TAZE, TAZE_A = {}, {}   # TAZE_A: aday tablosu için


def taze_al(sid, bri, st, L, taraf, hedef=None):
    """21.12: sinyal anında Volkano maç sayfasından (GetEventMarkets) aynı taraf için barem ve ±1/±2 GERÇEK oranları -> sinyal.vk_taze"""
    def kol():
        try:
            import iyms_kars as IK
            f = (VK.get("fx") or {}).get(bri)
            if not f:
                return
            v, _ = IK._vk_fx()
            d = v.get("Offer/GetEventMarkets", [("eventIds", f.get("ai")), ("dpId", v.DP_ID)])
            e = d[0] if isinstance(d, list) and d else (d or {})
            yid = "over" if taraf == "Üst" else "under"
            z = {}
            for mid in VK_MID.get(st, ()):
                for pz in e.get("m", []) or []:
                    if str(pz.get("id")) != mid:
                        continue
                    for b in pz.get("b", []) or []:
                        bl, od = num(b.get("bl")), num(b.get("od"))
                        if bl is not None and od and str(b.get("id")).lower() == yid and abs(bl - L) <= 6:   # 21.12: ±6 barem kaydı
                            z.setdefault(f"{bl - L:+.0f}" if bl != L else "+0", [bl, od])
            z["t"] = int(time.time())
            (TAZE if hedef is None else hedef)[sid] = z
        except Exception:
            pass
    import threading
    threading.Thread(target=kol, daemon=True).start()


def bahis_dene(c, iid, bri, tip, taraf, st, L, ceyrek, sabit, mac, se, sd, deger=None):
    if not BAHIS_AKTIF:
        return
    d = durus(sabit)
    if not (tip == "ucuz" and taraf == "Alt"):              # 21.12 kullanıcı: SADECE Ucuz ALT, her çeyrek/duruş, Volkano'da sinyal baremi + B_BAREM_EK
        return
    if d in B_KAPALI_DURUS:               # 22.12 kullanıcı: çeyrek arası (100-300 sn) bahis yok — gerçek 16 bahis %50, geçmiş 38 sinyal %36
        return
    a = (iid, tip, taraf, ceyrek)
    if a in _BOYNANAN or sum(1 for x in _BOYNANAN if x[0] == iid) >= 3:
        return
    if (iid, se, sd) in _BDURUS:          # 22.12: aynı duruşta (skor değişmeden) 2. bahis yok — çeyrek arasında iddaa Ç numarasını değiştirince çift bahis oluyordu
        return
    _BOYNANAN.add(a)
    _BDURUS.add((iid, se, sd))
    import threading
    threading.Thread(target=_bahis_kol, args=(iid, bri, tip, taraf, st, L + B_BAREM_EK, ceyrek, d, mac, se, sd), daemon=True).start()   # +3 barem


def _vk_bet(bri, st, L, taraf):
    """Volkano'da taze oran + kupon satırı -> (bet, oran) ya da (None, neden)"""
    import iyms_kars as IK
    f = (VK.get("fx") or {}).get(bri)
    if not f:
        return None, "Volkano'da maç yok"
    v, _ = IK._vk_fx()
    d = v.get("Offer/GetEventMarkets", [("eventIds", f.get("ai")), ("dpId", v.DP_ID)])
    e = d[0] if isinstance(d, list) and d else (d or {})
    yid = "over" if taraf == "Üst" else "under"
    for mid in VK_MID.get(st, ()):
        for pz in e.get("m", []) or []:
            if str(pz.get("id")) != mid:
                continue
            for b in pz.get("b", []) or []:
                if num(b.get("bl")) == L and str(b.get("id")).lower() == yid:
                    od = num(b.get("od"))
                    bet = {"BetCode": b.get("bc") or pz.get("bc") or e.get("bc"), "EventId": f.get("ai"), "EventStartTime": e.get("sd") or f.get("sd"),
                           "EventMarketBetBaseline": b.get("bl"), "EventMarketBetId": b.get("id"), "EventMarketBetName": b.get("n"),
                           "EventMarketBetPrice": od, "ParticipantId": None, "LeagueId": e.get("lei") or f.get("lei"), "MarketId": mid,
                           "IsFixed": False, "SportId": 3, "IsLive": True, "MarketName": pz.get("n") or "Total"}
                    eksik = [k for k in ("BetCode", "EventId", "EventStartTime", "EventMarketBetId", "LeagueId") if not bet.get(k)]
                    return (bet, od) if not eksik else (None, f"kupon alanı eksik {eksik}")
    return None, f"Volkano {taraf} {L} pazarı yok/kapalı"


def _bahis_kol(iid, bri, tip, taraf, st, L, ceyrek, d, mac, se, sd):
    c = db()
    kay = dict(t=int(time.time()), iid=iid, mac=mac, tip=tip, taraf=taraf, pazar=st, cizgi=L, ceyrek=ceyrek, durus=d, se=se, sd=sd)
    durum, neden, od, kabul, tk = "atla", "", None, None, None
    try:
        import vk_canli as K
        t0 = time.time()
        while time.time() - t0 < B_SABIR and (SKOR.get(iid) or (se, sd))[:2] == (se, sd):   # 21.12: skor aynı kaldıkça pazar açılınca / oran gelince tekrar
            bet, x = _vk_bet(bri, st, L, taraf)
            if not bet:
                neden = x
            elif x < B_MIN_ORAN:
                neden, od = f"oran {x} < {B_MIN_ORAN}", x
            elif not os.path.exists(B_ANAHTAR):
                durum, od, neden = "kuru", x, "CANLI_BASKET yok"
                break
            else:
                od = x
                g = {"ActionCreatedDatetime": None, "ActionId": None, "AcceptPriceChanges": False, "ClientFingerprint": None, "Systems": None,
                     "Amount": B_TUTAR, "TicketBets": [bet], "Currency3LetterId": "EUR", "Context": "Sport", "SplitTicket": False}
                ok, r = K._gonder(g)
                tk, kabul, neden = r.get("ticket"), r.get("kabul_oran"), str(r.get("son_durum") or r.get("payin"))[:120]
                if ok:
                    durum = "oynandi"
                    break
                durum = "ret"
            time.sleep(4)
    except Exception as ex:
        durum, neden = "hata", repr(ex)[:150]
    if durum not in ("oynandi", "kuru") and (SKOR.get(iid) or (se, sd))[:2] != (se, sd):
        neden = f"skor değişti · {neden}"
    c.execute("INSERT INTO bahis (t, iid, mac, tip, taraf, pazar, cizgi, ceyrek, durus, se, sd, oran, kabul, durum, neden, ticket) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (kay["t"], iid, mac, tip, taraf, st, L, ceyrek, d, se, sd, od, kabul, durum, neden, tk))
    c.commit(); c.close()
    log(f"🎫 BAHİS {durum.upper()} [{tip} {taraf} Ç{ceyrek} {d}] {mac} | {PAZAR[st][0]} {taraf} {L} @{od} kabul {kabul} · {neden}")


def tur(c):
    now = int(time.time())
    E = [e for e in (U.SI.get(EVENTS, timeout=15).json().get("data", {}).get("events", []) or []) if e.get("il")]
    VKD = vk_yukle()
    canli = esl = 0
    for e in E:
        iid = e.get("i")
        try:
            d = U.SI.get(DETAY.format(iid), timeout=10).json().get("data") or {}
        except Exception:
            continue
        sc = d.get("sc") or {}
        try:
            se, sd = int((sc.get("ht") or {}).get("c")), int((sc.get("at") or {}).get("c"))
        except (TypeError, ValueError):
            continue
        if se + sd == 0:
            continue                                     # başlamamış maç
        # skor HER turda güncellenir (pazarlar kapalı olsa bile — son dakikalarda iddaa toplamları kapatıyor)
        c.execute("UPDATE olay SET son_t=?, se=MAX(se, ?), sd=MAX(sd, ?) WHERE iid=?", (now, se, sd, iid))
        P = iddaa_pazar(d)
        if not P:
            continue
        canli += 1
        mac, lig = f"{e.get('hn')} - {e.get('an')}", lig_ad(e.get("ci"))
        q = (sc.get("ht") or {}).get("qs") or []
        sk = SKOR.get(iid)
        if not sk or sk[:2] != (se, sd):
            SKOR[iid] = sk = (se, sd, now)
        sabit = now - sk[2]
        dk = (f"Ç{len(q)}" if q else "") + (f" ⏸{sabit}sn" if sabit >= SABIT_SN else "")
        vk = VKD.get(str(e.get("bri"))) or {}
        esl += bool(vk)
        if lig:
            c.execute("UPDATE sinyal SET lig=? WHERE iid=? AND (lig IS NULL OR lig='' OR lig GLOB '[0-9]*')", (lig, iid))
        c.execute("INSERT INTO olay (iid, mac, lig, ilk_t, son_t, se, sd, sc, bri) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(iid) DO UPDATE SET son_t=excluded.son_t, lig=excluded.lig, se=MAX(se, excluded.se), sd=MAX(sd, excluded.sd), sc=excluded.sc, bri=excluded.bri, bitti=0",
                  (iid, mac, lig, now, now, se, sd, json.dumps(sc, ensure_ascii=False)[:2000], str(e.get("bri") or "")))
        # değer: her iddaa Alt/Üst tarafı × Volkano adil ihtimali
        D, ucuz = {}, []
        for st, L_ in P.items():
            k = PAZAR[st][2]
            mer = vk.get(k) if k else None
            for L, a, u in L_:
                pu = p_ust(mer, L)
                if pu is None:
                    continue
                da, du = round(a * (1 - pu), 3), round(u * pu, 3)
                D[f"{st}|{L}"] = [a, u, round(pu, 3), da, du]
                for taraf, od, dv in (("Alt", a, da), ("Üst", u, du)):
                    if dv <= ESIK_D:
                        ucuz.append((st, L, taraf, od, dv, mer))
        A = {st: min(((abs(a - u), L, a, u) for L, a, u in L_))[1:] for st, L_ in P.items()}
        Lh = H.setdefault(iid, [])
        if not Lh or Lh[-1][3] != A:
            c.execute("INSERT INTO an VALUES (?,?,?,?,?,?,?)", (iid, now, se, sd, dk, json.dumps({str(k): v for k, v in A.items()}),
                                                              json.dumps({"deger": D, "vk": {k: {str(L): v for L, v in z.items()} for k, z in vk.items()}})))
        Lh.append((now, se, sd, A))
        while Lh and now - Lh[0][0] > 300:
            Lh.pop(0)
        # SİNYAL 1: ucuz (değer) — sadece skor ≥SABIT_SN duruyorken (ara/mola), Volkano skor durduktan SONRA okunmuşsa
        #           ve aynı taraf üst üste iki turda ucuzsa (anlık oran gecikmesi sinyal sayılmaz)
        simdi = {(x[0], x[1], x[2]) for x in ucuz}
        onceki = ONCE.get(iid, set())
        ONCE[iid] = simdi
        # 22.12 ADAY (sadece kayıt): skor ADAY_SN..SABIT_SN sn duruyor, Volkano duruştan sonra okunmuş, Alt 2 tur üst üste ucuz
        if ADAY_SN <= sabit < SABIT_SN and VK["t"] > sk[2] + 5 and ADAY.get(iid) != sk[2]:
            ad = [x for x in ucuz if x[2] == "Alt" and (x[0], x[1], x[2]) in onceki and x[0] != 64]
            if ad:
                ADAY[iid] = sk[2]
                a_st, a_L, _, a_od, a_dv, _ = min(ad, key=lambda x: x[4])
                try:
                    cur_a = c.execute("INSERT INTO aday (iid, t, mac, lig, ceyrek, sabit, se, sd, pazar, taraf, cizgi, oran, deger) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                      (iid, now, mac, lig, len(q), sabit, se, sd, a_st, "Alt", a_L, a_od, a_dv))
                    taze_al(cur_a.lastrowid, str(e.get("bri")), a_st, a_L, "Alt", TAZE_A)
                    log(f"🏀🔎 ADAY {mac} | Ç{len(q)} ⏸{sabit}sn {se}-{sd} | {PAZAR[a_st][0]} Alt {a_L} iddaa {a_od} · değer {a_dv} (kayıt, bahis yok)")
                except Exception as ex:
                    log("ADAY hata", ex)
        guvenli = sabit >= SABIT_SN and VK["t"] > sk[2] + 5
        ucuz = [x for x in ucuz if (x[0], x[1], x[2]) in onceki] if guvenli else []
        if ucuz:
            yon = "Üst" if sum(1 if x[2] == "Üst" else -1 for x in ucuz) >= 0 else "Alt"
            ayni = [x for x in ucuz if x[2] == yon]
            guc = len({x[0] for x in ayni})
            ss = SON_SIN.get((iid, "ucuz"))
            if not (ss and ss[1] == yon and now - ss[0] < TEKRAR):
                SON_SIN[(iid, "ucuz")] = (now, yon)
                st, L, taraf, od, dv, mer = min(ayni, key=lambda x: x[4])
                cur_u = c.execute("""INSERT INTO sinyal (iid, t, mac, lig, dk, se, sd, yon, guc, ana_eski, ana_yeni, delta, puan_pencere, js, tip, pazar, taraf, cizgi, oran, deger, vk)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (iid, now, mac, lig, dk, se, sd, yon, guc, None, L, None, None,
                           json.dumps([{"pazar": PAZAR[x[0]][0], "barem": x[1], "taraf": x[2], "oran": x[3], "deger": x[4]} for x in ayni], ensure_ascii=False),
                           "ucuz", st, taraf, L, od, dv, json.dumps(vk_oranlar(mer, L, taraf))))
                log(f"🏀💰 UCUZ {mac} | {dk} {se}-{sd} | {PAZAR[st][0]} {taraf} {L} iddaa {od} · değer {dv} · güç {guc}")
                taze_al(cur_u.lastrowid, str(e.get("bri")), st, L, taraf)          # 21.12: Volkano GERÇEK oranı (maç sayfası; snapshot şişik)
                bahis_dene(c, iid, str(e.get("bri")), "ucuz", taraf, st, L, len(q), sabit, mac, se, sd, dv)
        # SİNYAL 0: ANİ — iddaa'nın (Betradar modelinin) GERÇEK çizgisi tek turda ≥2 pazarda aynı yöne oynadı.
        #   Fırsat: o an Volkano çizgisi ne kadar geride (fark) ve sonraki 15/30/60/120 sn'de Volkano takip ediyor mu
        M = {st: medyan(L_, PAZAR[st][2]) for st, L_ in P.items()}
        VM = {k: vk_medyan(z, k) for k, z in vk.items()}
        for sid, (tiid, t0, k, z) in list(TAKIP.items()):
            if tiid != iid:
                continue
            for sn in TAKIP_SN:
                if str(sn) not in z and now - t0 >= sn:
                    z[str(sn)] = VM.get(k)
            if len(z) > len(TAKIP_SN) or now - t0 > 200:
                c.execute("UPDATE sinyal SET takip=? WHERE id=?", (json.dumps(z), sid)); TAKIP.pop(sid)
        on = ONCEKI.get(iid)
        ONCEKI[iid] = (se, sd, M)
        if on:
            se1, sd1, M1 = on
            yonler = {}
            for st, m in M.items():
                if m is None or M1.get(st) is None or abs(m - M1[st]) < ANI_ESIK[st]:
                    continue
                y = "Üst" if m > M1[st] else "Alt"
                k_ = PAZAR[st][2]
                vm = VM.get(k_) if k_ else None
                iL, ia, iu = min(P[st], key=lambda x: abs(x[0] - m))     # iddaa'da gerçek çizgiye en yakın barem ve o anki oranı
                yonler.setdefault(y, []).append({"st": st, "pazar": PAZAR[st][0], "i_eski": M1[st], "i_yeni": m, "i_barem": iL, "i_oran": iu if y == "Üst" else ia,
                                                 "vk": vm, "fark": round(m - vm, 1) if vm is not None else None})
            for y, Lm in yonler.items():
                if len(Lm) < 2:
                    continue
                ss = SON_SIN.get((iid, "ani"))
                if ss and ss[1] == y and now - ss[0] < TEKRAR:
                    continue
                SON_SIN[(iid, "ani")] = (now, y)
                ana = next((x for x in Lm if x["st"] == 140), next((x for x in Lm if x["vk"] is not None), Lm[0]))
                k_ = PAZAR[ana["st"]][2]
                mer = vk.get(k_) if k_ else None
                vL = vk_ana(mer, ana["vk"])                     # Volkano'da oynanacak barem (Volkano'nun kendi ana çizgisi)
                od = (mer[vL][1] if y == "Üst" else mer[vL][0]) if vL is not None else None
                pp = (se + sd) - (se1 + sd1)
                cur = c.execute("""INSERT INTO sinyal (iid, t, mac, lig, dk, se, sd, yon, guc, ana_eski, ana_yeni, delta, puan_pencere, js, tip, pazar, taraf, cizgi, oran, fark, vk, takip)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (iid, now, mac, lig, dk, se, sd, "çıkış" if y == "Üst" else "düşüş", len(Lm), ana["i_eski"], ana["i_yeni"],
                           round(ana["i_yeni"] - ana["i_eski"], 1), pp, json.dumps(Lm, ensure_ascii=False), "ani", ana["st"], y,
                           vL if vL is not None else round(ana["i_yeni"] * 2) / 2, od, ana["fark"],
                           json.dumps(vk_oranlar(mer, vL, y) if vL is not None else {}), json.dumps({"0": ana["vk"]})))
                if k_ and ana["vk"] is not None:
                    TAKIP[cur.lastrowid] = (iid, now, k_, {"0": ana["vk"]})
                log(f"🏀⚡ ANİ {mac} | {dk} {se}-{sd} | {len(Lm)} pazar {y} · " + " · ".join(
                    f"{x['pazar']} iddaa {x['i_eski']}→{x['i_yeni']} ({y} {x['i_barem']} @{x['i_oran']})" + (f" / Volkano {x['vk']} (fark {x['fark']:+})" if x['vk'] is not None else "") for x in Lm)
                    + (f" · Volkano {y} {vL} @{od}" if od else "") + f" · turda {pp} sayı")
                if vL is not None and k_ in ("t", "1", "2"):
                    bahis_dene(c, iid, str(e.get("bri")), "ani", y, ana["st"], vL, len(q), sabit, mac, se, sd)
        # SİNYAL 2: barem hareketi (20.12 kapalı)
        if not BAREM_AKTIF:
            continue
        eski = [x for x in Lh if 40 <= now - x[0] <= PENCERE] or [x for x in Lh if now - x[0] > PENCERE][-1:]
        if not eski:
            continue
        t0, se0, sd0, A0 = eski[0]
        hareket = {}
        for st, (ad, esik, _k) in PAZAR.items():
            if st in A and st in A0 and abs(A[st][0] - A0[st][0]) >= esik:
                hareket[str(st)] = {"ad": ad, "eski": A0[st][0], "yeni": A[st][0], "delta": round(A[st][0] - A0[st][0], 1)}
        if not hareket or ("140" not in hareket and len(hareket) < 2):
            continue
        yon = "çıkış" if sum(1 if v["delta"] > 0 else -1 for v in hareket.values()) > 0 else "düşüş"
        ss = SON_SIN.get((iid, "barem"))
        if ss and ss[1] == yon and now - ss[0] < TEKRAR:
            continue
        SON_SIN[(iid, "barem")] = (now, yon)
        m = hareket.get("140") or {"eski": (A0.get(140) or [None])[0], "yeni": (A.get(140) or [None])[0], "delta": None}
        pp = (se + sd) - (se0 + sd0)
        taraf = "Alt" if yon == "düşüş" else "Üst"
        c.execute("""INSERT INTO sinyal (iid, t, mac, lig, dk, se, sd, yon, guc, ana_eski, ana_yeni, delta, puan_pencere, js, tip, pazar, taraf, cizgi, vk)
                     VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (iid, now, mac, lig, dk, se, sd, yon, len(hareket), m["eski"], m["yeni"], m["delta"], pp, json.dumps(hareket, ensure_ascii=False),
                   "barem", 140, taraf, m["yeni"], json.dumps(vk_oranlar(vk.get("t"), m["yeni"], taraf) if m["yeni"] is not None else {})))
        log(f"🏀 BAREM {mac} | {dk} {se}-{sd} | {yon} · güç {len(hareket)} · toplam {m['eski']}→{m['yeni']} · pencerede {pp} sayı")
    listede = {e.get("i") for e in E}
    for iid, se, sd in c.execute("SELECT iid, se, sd FROM olay WHERE bitti=0 AND son_t < ?", (now - BITTI_SN,)).fetchall():
        if iid in listede:
            continue                                     # hâlâ canlı listede (uzun ara) — bitmedi
        c.execute("UPDATE olay SET bitti=1 WHERE iid=?", (iid,))   # sonuç teyit() ile Goaloo/NowGoal maç sonu listesinden
        H.pop(iid, None); SKOR.pop(iid, None); ONCE.pop(iid, None); ONCEKI.pop(iid, None); ADAY.pop(iid, None)
        for sid in [k for k, v in TAKIP.items() if v[0] == iid]:
            c.execute("UPDATE sinyal SET takip=? WHERE id=?", (json.dumps(TAKIP.pop(sid)[3]), sid))
    for sid, z in list(TAZE.items()):                    # 21.12: arka planda okunan taze Volkano oranları
        c.execute("UPDATE sinyal SET vk_taze=? WHERE id=?", (json.dumps(z), sid)); TAZE.pop(sid, None)
    for aid, z in list(TAZE_A.items()):
        c.execute("UPDATE aday SET vk_taze=? WHERE id=?", (json.dumps(z), aid)); TAZE_A.pop(aid, None)
    teyit(c, now)
    c.commit()
    return len(E), canli, esl


GL_URL = "https://live.goaloo.live/gf/nba/us.xml"   # Goaloo/NowGoal basket listesi: dün+bugün+yarın, durum (-1 = bitti), maç sonu skoru
GL = {"t": 0, "M": []}
TEYIT_SN, YEDEK_SN = 120, 3 * 3600   # teyit denemesi aralığı · Goaloo'da bulunamazsa son görülen skorla kapatma süresi
_STOP = {"fc", "bc", "bk", "kk", "cb", "club", "basket", "basketball", "team", "the", "de", "of", "sc", "ac", "as", "us"}


def gl_liste():
    if time.time() - GL["t"] < TEYIT_SN - 10:
        return GL["M"]
    import re, requests
    M = []
    try:
        b = requests.get(GL_URL, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36",
                                          "Referer": "https://live.goaloo.live/basketball"}, timeout=20).text
        for satir in re.findall(r"<h><!\[CDATA\[(.*?)\]\]></h>", b, re.S):
            x = satir.split("^")
            if len(x) < 13 or not x[0].isdigit():
                continue
            t = [int(v) for v in re.findall(r"\d+", x[4])]
            if len(t) < 6:
                continue
            ko = datetime(t[0], t[1], t[3], t[4], t[5], tzinfo=timezone.utc).timestamp()     # JS ayı: "2026,12-1,20,..."
            try:
                M.append({"id": x[0], "ko": ko, "st": int(x[5]), "lig": x[1], "ev": re.sub(r"\[[^\]]*\]$", "", x[8]).strip(),
                          "dep": re.sub(r"\[[^\]]*\]$", "", x[10]).strip(), "h": int(x[11]), "a": int(x[12])})
            except ValueError:
                continue
        GL.update(t=time.time(), M=M)
        log(f"Goaloo listesi {len(M)} maç · biten {sum(1 for m in M if m['st'] == -1)}")
    except Exception as ex:
        log("Goaloo okunamadı", repr(ex)[:120]); GL["t"] = time.time()
    return GL["M"]


def _nz(x):
    import re
    x = re.sub(r"[^a-z0-9]+", " ", (x or "").lower())
    return " ".join(w for w in x.split() if w not in _STOP)


def _benz(a, b):
    from difflib import SequenceMatcher
    a, b = _nz(a), _nz(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 0.95
    r = SequenceMatcher(None, a, b).ratio()
    A, B = [w for w in a.split() if len(w) >= 3], [w for w in b.split() if len(w) >= 3]
    if A and B:
        ort = sum(1 for x in A if any(x == y or x.startswith(y[:4]) or y.startswith(x[:4]) or SequenceMatcher(None, x, y).ratio() >= 0.8 for y in B))
        r = max(r, 0.9 * ort / min(len(A), len(B)))
    return r


def gl_bul(mac, son_t, se, sd, M):
    """iddaa maçı -> Goaloo'daki BİTMİŞ maç: başlama saati iddaa'da SON görüldüğü andan önceki 4 saat içinde, isim benzer.
    İsim çok benzerse (≥1.6) skor kontrolü yok; değilse son görülen skor maç sonunu aşamaz (±3 tolerans)."""
    ev, _, dep = mac.partition(" - ")
    en = None
    for m in M:
        if m["st"] != -1 or not (son_t - 4 * 3600 <= m["ko"] <= son_t):
            continue
        s1, s2 = _benz(ev, m["ev"]), _benz(dep, m["dep"])
        if min(s1, s2) < 0.3 or s1 + s2 < 0.9:
            continue
        if s1 + s2 < 1.6 and (m["h"] < se - 3 or m["a"] < sd - 3 or (m["h"] + m["a"]) - (se + sd) > 120):
            continue
        if en is None or s1 + s2 > en[0]:
            en = (s1 + s2, m)
    return en[1] if en else None


def vk_sonuc(bri):
    """21.12: Volkano sonuç servisi — sportfeedresultsapi.xtreme.bet/api/public/Results/Sport/sr:match:{bri} -> (ev, dep) maç sonu ya da None.
    FullTime (type 100) varsa maç bitmiştir. Uzatmalı maçlar log'a yazılır (FullTime uzatmayı içeriyor mu kontrol için)."""
    if not bri:
        return None
    try:
        import requests
        d = requests.get(f"https://sportfeedresultsapi.xtreme.bet/api/public/Results/Sport/sr:match:{bri}", timeout=10).json() or {}
        P = d.get("periods") or []
        ft = next((p for p in P if p.get("type") == 100), None)
        if not ft:
            return None
        h, a = int(ft["homeScore"]), int(ft["awayScore"])
        ot = [p for p in P if "over" in str(p.get("typeName", "")).lower()]
        if ot:                                                 # uzatma: FullTime'ın içerip içermediğini sonra kontrol etmek için log
            log("Volkano sonuç UZATMA", bri, [(p.get("typeName"), p.get("homeScore"), p.get("awayScore")) for p in P])
        return h, a
    except Exception:
        return None


def teyit(c, now):
    """biten maçların sonucunu Goaloo maç sonu listesinden al (kesin=1); 3 saatte bulunamazsa son görülen skorla (kesin=2)"""
    if now - GL.get("son_teyit", 0) < TEYIT_SN:
        return
    GL["son_teyit"] = now
    R = c.execute("""SELECT o.iid, o.mac, o.ilk_t, o.son_t, o.se, o.sd, o.bri FROM olay o WHERE o.bitti=1 AND o.son_t > ?
                     AND (EXISTS (SELECT 1 FROM sinyal s WHERE s.iid=o.iid AND (s.kesin IS NULL OR s.kesin != 1))
                          OR EXISTS (SELECT 1 FROM aday a WHERE a.iid=o.iid AND (a.kesin IS NULL OR a.kesin != 1)))""", (now - 30 * 3600,)).fetchall()
    if not R:
        return
    M = None
    n1 = n2 = n0 = 0
    for iid, mac, ilk_t, son_t, se, sd, bri in R:
        v = vk_sonuc(bri)                                  # 21.12: önce Volkano sonuç servisi (Betradar numarasıyla, birebir)
        if v:
            c.execute("UPDATE olay SET se=?, sd=? WHERE iid=?", (v[0], v[1], iid))
            c.execute("UPDATE sinyal SET son_se=?, son_sd=?, sonuc_t=COALESCE(sonuc_t, ?), kesin=1 WHERE iid=?", (v[0], v[1], now, iid))
            c.execute("UPDATE aday SET son_se=?, son_sd=?, kesin=1 WHERE iid=?", (v[0], v[1], iid))
            n0 += 1
            continue
        if M is None:
            M = gl_liste()
        m = gl_bul(mac, son_t, se, sd, M) if M else None
        if m:
            c.execute("UPDATE olay SET se=?, sd=? WHERE iid=?", (m["h"], m["a"], iid))
            c.execute("UPDATE sinyal SET son_se=?, son_sd=?, sonuc_t=COALESCE(sonuc_t, ?), kesin=1 WHERE iid=?", (m["h"], m["a"], now, iid))
            c.execute("UPDATE aday SET son_se=?, son_sd=?, kesin=1 WHERE iid=?", (m["h"], m["a"], iid))
            n1 += 1
        elif now - son_t > YEDEK_SN:
            c.execute("UPDATE sinyal SET son_se=?, son_sd=?, sonuc_t=?, kesin=2 WHERE iid=? AND sonuc_t IS NULL", (se, sd, now, iid))
            c.execute("UPDATE aday SET son_se=?, son_sd=?, kesin=2 WHERE iid=? AND kesin IS NULL", (se, sd, iid))
            n2 += 1
    if n0 or n1 or n2:
        log(f"sonuç teyidi: {n0} maç Volkano sonuç servisi · {n1} maç Goaloo · {n2} maç bulunamadı (son görülen skorla)")


def duzelt(c):
    """bot açılışında: son 30 saatte biten maçlar için Goaloo teyidini hemen dene (eski donmuş skorlar dahil)"""
    GL["son_teyit"] = 0
    teyit(c, time.time())
    c.commit()


def sonuc(s):
    """taraf yönünde tuttu mu: maç toplamı (140/64 maç toplamıyla değil — 64 yarı, sonuçta sayılmaz) / takım toplamı"""
    if s["son_se"] is None or s.get("cizgi") is None or s.get("pazar") == 64 or s.get("kesin") not in (1, 2):
        return None
    top = {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}.get(s.get("pazar") or 140)
    if top is None or top == s["cizgi"]:
        return None
    return top > s["cizgi"] if s.get("taraf") == "Üst" else top < s["cizgi"]


def ozet(c, n_ev, n_canli, n_vk):
    c.row_factory = sqlite3.Row
    S = [dict(r) for r in c.execute("SELECT * FROM sinyal ORDER BY t DESC LIMIT 3000")]
    c.row_factory = None
    now = time.time()
    for s in S:
        s["tip"] = s.get("tip") or "barem"
        s["saat"] = datetime.fromtimestamp(s["t"], TR).strftime("%d.%m %H:%M")
        s["tut"] = sonuc(s)
        s["hareket"] = json.loads(s.pop("js") or "[]")
        s["vk"] = json.loads(s.get("vk") or "{}")
        s["takip"] = json.loads(s.get("takip") or "{}")
        s["pazar_ad"] = (PAZAR.get(s.get("pazar") or 140) or ("",))[0]
    G = {}
    for s in S:
        if s["tut"] is None:
            continue
        k = (s["tip"], "3+" if s["guc"] >= 3 else str(s["guc"]), s["taraf"] or s["yon"])
        z = G.setdefault(k, {"tip": k[0], "guc": k[1], "taraf": k[2], "n": 0, "tut": 0})
        z["n"] += 1; z["tut"] += bool(s["tut"])
    out = {"at": int(now), "canli_mac": n_canli, "iddaa_basket": n_ev, "vk_mac": n_vk, "esik": ESIK_D,
           "canli": [s for s in S if now - s["t"] <= 1800 and s["sonuc_t"] is None][:50],
           "gecmis": [s for s in S if s["sonuc_t"] is not None][:60],
           "basari": sorted(G.values(), key=lambda z: ({"ani": 0, "ucuz": 1}.get(z["tip"], 2), z["guc"], z["taraf"]), reverse=False),
           "toplam": {"sinyal": len(S), "biten": sum(1 for s in S if s["sonuc_t"]), "ucuz": sum(1 for s in S if s["tip"] == "ucuz"), "ani": sum(1 for s in S if s["tip"] == "ani")}}
    json.dump(out, open(OZET + ".tmp", "w"), ensure_ascii=False); os.replace(OZET + ".tmp", OZET)


# ───────────── MAÇ ÖNCESİ (21.12 kullanıcı): iddaa + Volkano maç önü toplam oranları, maç önü UCUZ sinyalleri ─────────────
# iddaa maç önü pazarları: 114 maç toplamı · 619 ev · 620 dep (Alt/Üst). Volkano: aynı maç (Betradar) maç sayfası (GetEventMarkets — TAZE, snapshot değil)
# 225/18 maç toplamı · 227/228 takım toplamları -> marjsız adil ihtimal. Değer = iddaa oranı × Volkano adil ihtimali; ≤ ON_ESIK -> maç önü sinyal.
# Her 10 dk bir tur (ayrı iş parçacığı, canlı kaydı yavaşlatmaz). Sonuç: maç canlıya geçince olay tablosu + Goaloo teyidiyle (aynı iid).
ON_PAZAR = {114: ("Maç toplamı", "t", 140), 619: ("Ev toplamı", "1", 615), 620: ("Dep toplamı", "2", 616)}
ON_VK = {"t": ("225", "18"), "1": ("227",), "2": ("228",)}
ON_ESIK, ON_SN = 0.77, 600   # 21.12: maç önü değer ortancası 0.80, en düşük %10 ≈ 0.77
ON_YAKIN, ON_YAKIN_SN = 5400, 120   # 21.12: başlamaya 90 dk kala 2 dk'da bir


def on_db(c):
    c.execute("""CREATE TABLE IF NOT EXISTS on_kayit (iid INTEGER, t INTEGER, ko INTEGER, mac TEXT, lig TEXT, bri TEXT, idd TEXT, vk TEXT)""")
    c.execute("CREATE INDEX IF NOT EXISTS on_kayit_i ON on_kayit (iid, t)")
    c.execute("""CREATE TABLE IF NOT EXISTS on_sinyal (id INTEGER PRIMARY KEY AUTOINCREMENT, iid INTEGER, t INTEGER, ko INTEGER, mac TEXT, lig TEXT,
                 pazar INTEGER, taraf TEXT, cizgi REAL, oran REAL, deger REAL, vk_oran REAL, vk TEXT, UNIQUE (iid, pazar, taraf, cizgi))""")


def _vk_mer(e, k):
    Z = {}
    for pz in e.get("m", []) or []:
        if str(pz.get("id")) not in ON_VK[k]:
            continue
        for b in pz.get("b", []) or []:
            L, od, yid = num(b.get("bl")), num(b.get("od")), str(b.get("id")).lower()
            if L is None or not od or yid not in ("under", "over"):
                continue
            z = Z.setdefault(L, [None, None]); z[0 if yid == "under" else 1] = od
    return {L: tuple(v) for L, v in Z.items() if v[0] and v[1]}


def on_tur(yakin=False):
    """yakin=True: sadece 90 dk içinde başlayacak maçlar (2 dk'da bir — maça yakın ucuzlama, 21.12 kullanıcı)"""
    import iyms_kars as IK
    c = db(); on_db(c)
    now = int(time.time())
    E = U.SI.get("https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0", timeout=20).json().get("data", {}).get("events", []) or []
    E = [e for e in E if e.get("bri") and (e.get("d") or 0) > now and (e.get("d") or 0) - now < (ON_YAKIN if yakin else 36 * 3600)]
    if not E:
        c.close(); return
    v, _ = IK._vk_fx()
    F = []
    for pf in ("P", ""):
        try:
            F = (v.get("Offer/GetFixtures", [("sportId", 3)] + ([("phaseFilter", pf)] if pf else []) + [("dpId", v.DP_ID)]) or {}).get("f") or []
        except Exception:
            F = []
        if F:
            break
    ed = {}
    for f in F:
        for x in f.get("v") or []:
            if str(x.get("pn")).lower() == "betradar" and x.get("ed"):
                ed[str(x.get("ed"))] = f
    n_esl = n_sin = 0
    for e in E:
        f = ed.get(str(e.get("bri")))
        if not f:
            continue
        try:
            d = U.SI.get(DETAY.format(e["i"]), timeout=10).json().get("data") or {}
            vd = v.get("Offer/GetEventMarkets", [("eventIds", f.get("ai")), ("dpId", v.DP_ID)])
        except Exception:
            continue
        ve = vd[0] if isinstance(vd, list) and vd else (vd or {})
        P = {}
        for m in d.get("m", []) or []:
            if m.get("st") in ON_PAZAR and m.get("s") == 1:
                L = num(m.get("sov")); o = {str(x.get("n")).strip(): num(x.get("odd")) for x in (m.get("o") or [])}
                if L is not None and o.get("Alt") and o.get("Üst"):
                    P.setdefault(m["st"], []).append((L, o["Alt"], o["Üst"]))
        if not P:
            continue
        n_esl += 1
        mac, lig, ko = f"{e.get('hn')} - {e.get('an')}", lig_ad(e.get("ci")), int(e.get("d") or 0)
        VKM = {k: _vk_mer(ve, k) for k in ON_VK}
        c.execute("INSERT INTO on_kayit VALUES (?,?,?,?,?,?,?,?)", (e["i"], now, ko, mac, lig, str(e.get("bri")),
                  json.dumps({str(k): x for k, x in P.items()}), json.dumps({k: {str(L): x for L, x in z.items()} for k, z in VKM.items()})))
        for st, L_ in P.items():
            ad, k, _ = ON_PAZAR[st]
            mer = VKM.get(k)
            for L, a, u in L_:
                pu = p_ust(mer, L)
                if pu is None:
                    continue
                for taraf, od, dv in (("Alt", a, a * (1 - pu)), ("Üst", u, u * pu)):
                    if dv > ON_ESIK:
                        continue
                    vo = (mer.get(L) or (None, None))[0 if taraf == "Alt" else 1] if mer else None
                    try:
                        c.execute("INSERT INTO on_sinyal (iid, t, ko, mac, lig, pazar, taraf, cizgi, oran, deger, vk_oran, vk) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (e["i"], now, ko, mac, lig, st, taraf, L, od, round(dv, 3), vo, json.dumps(vk_oranlar(mer, L, taraf))))
                        n_sin += 1
                        log(f"🏀🕒 MAÇ ÖNÜ UCUZ {mac} | {(ko - now) / 3600:.1f} sa kala | {ad} {taraf} {L} iddaa {od} · değer {dv:.2f} · Volkano {vo}")
                    except sqlite3.IntegrityError:
                        pass
    c.commit(); c.close()
    if not yakin or n_sin:
        log(f"maç önü tur{' (90 dk içi)' if yakin else ''}: iddaa {len(E)} · Volkano maç önü {len(F)} · eşleşen {n_esl} · yeni sinyal {n_sin}")


def on_dongu():
    time.sleep(30)
    son_tam = 0
    while True:
        tam = time.time() - son_tam >= ON_SN
        try:
            on_tur(yakin=not tam)
        except Exception as ex:
            log("maç önü HATA", type(ex).__name__, str(ex)[:200])
        if tam:
            son_tam = time.time()
        time.sleep(ON_YAKIN_SN)


def calis():
    c = db()
    try:
        duzelt(c)
    except Exception as ex:
        log("düzeltme hatası", repr(ex)[:150])
    log("BASKET v2.1 başladı · ucuz ≤", ESIK_D, "· skor ≥", SABIT_SN, "sn sabit + 2 tur teyit", "· barem hareketi · tur", TUR_SN, "sn · bahis yok")
    import threading
    threading.Thread(target=on_dongu, daemon=True).start()   # 21.12: maç önü kayıt
    n = 0
    while True:
        t0 = time.time()
        try:
            a, b, v = tur(c); n += 1
            ozet(c, a, b, v)
            if n % 20 == 1:
                log(f"iddaa canlı basket {a} · oynanan {b} · Volkano eşleşen {v} · tur {time.time() - t0:.0f} sn")
        except Exception as ex:
            log("HATA", type(ex).__name__, str(ex)[:200]); time.sleep(10)
        time.sleep(max(3, TUR_SN - (time.time() - t0)))


if __name__ == "__main__":
    calis()
