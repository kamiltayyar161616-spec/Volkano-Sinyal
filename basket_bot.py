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
    c.execute("CREATE TABLE IF NOT EXISTS an (iid INTEGER, t INTEGER, se INTEGER, sd INTEGER, dk TEXT, ana TEXT, merdiven TEXT)")
    c.execute("CREATE INDEX IF NOT EXISTS an_i ON an (iid, t)")
    c.execute("""CREATE TABLE IF NOT EXISTS sinyal (id INTEGER PRIMARY KEY AUTOINCREMENT, iid INTEGER, t INTEGER, mac TEXT, lig TEXT, dk TEXT,
                 se INTEGER, sd INTEGER, yon TEXT, guc INTEGER, ana_eski REAL, ana_yeni REAL, delta REAL, puan_pencere INTEGER, js TEXT,
                 son_se INTEGER, son_sd INTEGER, sonuc_t INTEGER)""")
    var = [r[1] for r in c.execute("PRAGMA table_info(sinyal)")]
    for k, tip in (("tip", "TEXT"), ("pazar", "INTEGER"), ("taraf", "TEXT"), ("cizgi", "REAL"), ("oran", "REAL"), ("deger", "REAL"), ("vk", "TEXT"), ("takip", "TEXT"), ("fark", "REAL"), ("kesin", "INTEGER")):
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
        c.execute("INSERT INTO olay (iid, mac, lig, ilk_t, son_t, se, sd, sc) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(iid) DO UPDATE SET son_t=excluded.son_t, lig=excluded.lig, se=MAX(se, excluded.se), sd=MAX(sd, excluded.sd), sc=excluded.sc, bitti=0",
                  (iid, mac, lig, now, now, se, sd, json.dumps(sc, ensure_ascii=False)[:2000]))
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
                c.execute("""INSERT INTO sinyal (iid, t, mac, lig, dk, se, sd, yon, guc, ana_eski, ana_yeni, delta, puan_pencere, js, tip, pazar, taraf, cizgi, oran, deger, vk)
                             VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (iid, now, mac, lig, dk, se, sd, yon, guc, None, L, None, None,
                           json.dumps([{"pazar": PAZAR[x[0]][0], "barem": x[1], "taraf": x[2], "oran": x[3], "deger": x[4]} for x in ayni], ensure_ascii=False),
                           "ucuz", st, taraf, L, od, dv, json.dumps(vk_oranlar(mer, L, taraf))))
                log(f"🏀💰 UCUZ {mac} | {dk} {se}-{sd} | {PAZAR[st][0]} {taraf} {L} iddaa {od} · değer {dv} · güç {guc}")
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
        # SİNYAL 2: barem hareketi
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
        f = son_skor(iid)
        kesin = 1 if f else 2                            # 2 = detay yok, her turda güncellenen SON GÖRÜLEN skor (pazar kapalıyken de takip edildi)
        if f:
            se, sd = max(se, f[0]), max(sd, f[1])
        c.execute("UPDATE olay SET se=?, sd=? WHERE iid=?", (se, sd, iid))
        c.execute("UPDATE sinyal SET son_se=?, son_sd=?, sonuc_t=?, kesin=? WHERE iid=? AND sonuc_t IS NULL", (se, sd, now, kesin, iid))
        c.execute("UPDATE olay SET bitti=1 WHERE iid=?", (iid,))
        H.pop(iid, None); SKOR.pop(iid, None); ONCE.pop(iid, None); ONCEKI.pop(iid, None)
        for sid in [k for k, v in TAKIP.items() if v[0] == iid]:
            c.execute("UPDATE sinyal SET takip=? WHERE id=?", (json.dumps(TAKIP.pop(sid)[3]), sid))
    c.commit()
    return len(E), canli, esl


def son_skor(iid):
    """maç canlı listeden düştükten sonra detaydan son skor (yoksa None)"""
    try:
        sc = (U.SI.get(DETAY.format(iid), timeout=10).json().get("data") or {}).get("sc") or {}
        return int(sc["ht"]["c"]), int(sc["at"]["c"])
    except Exception:
        return None


def duzelt(c):
    """20.12: eski sonuçlar son dakikalarda donmuş skorla kapanmıştı -> biten maçların skorunu detaydan yeniden al"""
    n = d = 0
    for iid, se, sd in c.execute("SELECT iid, se, sd FROM olay WHERE bitti=1 AND son_t > ?", (time.time() - 3 * 86400,)).fetchall():
        f = son_skor(iid); n += 1
        if f and f[0] + f[1] > se + sd:
            c.execute("UPDATE olay SET se=?, sd=? WHERE iid=?", (f[0], f[1], iid))
            c.execute("UPDATE sinyal SET son_se=?, son_sd=?, kesin=1 WHERE iid=?", (f[0], f[1], iid)); d += 1
        elif f:
            c.execute("UPDATE sinyal SET kesin=1 WHERE iid=?", (iid,))
        else:
            c.execute("UPDATE sinyal SET kesin=0 WHERE iid=? AND kesin IS NULL", (iid,))
    c.commit()
    log(f"eski sonuç düzeltme: {n} maç kontrol · {d} maçın skoru güncellendi")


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


def calis():
    c = db()
    try:
        duzelt(c)
    except Exception as ex:
        log("düzeltme hatası", repr(ex)[:150])
    log("BASKET v2.1 başladı · ucuz ≤", ESIK_D, "· skor ≥", SABIT_SN, "sn sabit + 2 tur teyit", "· barem hareketi · tur", TUR_SN, "sn · bahis yok")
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
