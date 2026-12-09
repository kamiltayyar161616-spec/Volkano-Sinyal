"""09.12 kullanıcı: 🛡 GARANTİ KOMBİNE — ARB para sinyallerinden güvenli seçimlerle sanal kombine kuponlar (Volkano oranı).
Kaynaklar (kârlı olan iki ARB sinyali):
  💰 10.000 €+  : maça ≤ 60 dk kala, para yığılan (para payı − ihtimal ≥ 25 puan) tarafta 10.000 €+ -> o taraf
  🔄 GEL GEL    : Alt/Üst'te küçük para aşırı yığıldı -> karşı taraf
Güvenli çeviri: MS 1 / 2 -> Beraberlikte İade (DNB) 1 / 2 (X oynanmaz) · Üst L -> Üst L−1 · Alt L -> Alt L+1
Kupon: havuzdaki o günün (TR) başlamamış seçimleri; en erken maça 10 dk kala 5+ maç VE mix (en az 1 DNB + 1 Alt/Üst) varsa HEPSİYLE kombine,
       yoksa o maç kuponsuz kalır (karnede yine sayılır). Maç başına tek seçim. Kasa 250 €, her kupon sabit 5 €, Volkano vergisi
       (%12) yalnız toplam kârdan. Sanal — gerçek bahis yok."""
import json
import re
import sqlite3
import time
from datetime import datetime, timezone

import arb_para as A

KASA0, TUTAR, MIN_MAC, KAPAT_DK, VERGI = 250.0, 5.0, 3, 10, 0.12   # 09.12: 3 maç olunca kupon (kullanıcı: 6 fazla)
DNB_AD = re.compile(r"(?i)draw\s*no\s*bet|\bdnb\b|beraberlik(te)?\s*iade|remi.*(povrat|vra[cć]|nema)|bez\s*remi|ulog\s*se\s*vra|uloga")


def db(c):
    c.execute("""CREATE TABLE IF NOT EXISTS gl (key TEXT PRIMARY KEY, mac TEXT, lig TEXT, ko TEXT, kaynak TEXT, pazar TEXT, sec TEXT,
                 cz REAL, kaynak_sec TEXT, vk REAL, t INTEGER, mid INTEGER, kupon INTEGER, durum TEXT, sonuc TEXT, h INTEGER, a INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS gk (id INTEGER PRIMARY KEY AUTOINCREMENT, t INTEGER, n INTEGER, oran REAL, tutar REAL,
                 durum TEXT, getiri REAL)""")


def cevir(pazar, sec):
    """ARB seçimi -> (pazar, seçim, çizgi) güvenli hali ya da None"""
    s_ = str(sec).lower()
    if pazar == "1x2":
        return ("DNB", s_, None) if s_ in ("1", "2") else None
    L = A.CIZGI.get(pazar)
    if L is None:
        return None
    if s_ in ("üst", "over"):
        return ("AU", "Üst", L - 1) if L - 1 >= 0.5 else None
    return ("AU", "Alt", L + 1)


def vk_oran(ev, dep, ko, pazar, sec, cz):
    try:
        import joe
        P, _, _ = joe._vk_pazarlar(A._arb_ad(ev), A._arb_ad(dep), ko.timestamp(), ham=True)
        if not P:
            return None, "Volkano'da maç yok"
        if pazar == "AU":
            x = ((P.get("18") or {}).get(str(float(cz))) or {}).get("OVER" if sec == "Üst" else "UNDER")
            return (float(x["od"]), None) if x else (None, f"Volkano'da {sec} {cz:g} yok")
        S = (P.get("11") or {}).get("")                # 09.12: Volkano "Draw no bet" = pazar 11 (Betis–Como 1.87/1.83 ile doğrulandı)
        if S and set(S) == {"1", "2"}:
            return float(S[sec]["od"]), None
        for pid in ("16A", "16"):                     # yedek: Asya handikabı 0.0 (aynı bahis)
            S = (P.get(pid) or {}).get("0.0")
            if S and set(S) == {"1", "2"}:
                return float(S[sec]["od"]), None
        for pid, cz_ in P.items():
            S = cz_.get("")
            if not S or set(S) != {"1", "2"}:
                continue
            ad = str((next(iter(S.values())).get("m") or {}).get("n") or "")
            if DNB_AD.search(ad):
                return float(S[sec]["od"]), None
        return None, "Volkano'da beraberlikte iade yok"
    except Exception as e:
        return None, f"hata {type(e).__name__}"


def ekle(c, mid, pazar, sec, ko, lig, ev, dep, kaynak):
    k = A._ko(ko)
    if not k or k.timestamp() <= time.time():
        return
    cv = cevir(pazar, sec)
    if not cv:
        return
    pz, s, cz = cv
    # 09.12 kullanıcı: bir maçın hem Alt/Üst hem maç sonucu (DNB) şartı tutuyorsa İKİSİ de alınır (farklı kuponlara girer)
    key = f"{ev}|{dep}|{ko}|{pz}"
    if c.execute("SELECT 1 FROM gl WHERE mac=? AND ko=? AND pazar=?", (f"{ev} - {dep}", ko, pz)).fetchone():
        return                                                  # maç + pazar türü başına tek seçim (ilk gelen; eski anahtar biçimi de sayılır)
    o, neden = vk_oran(ev, dep, k, pz, s, cz)
    durum = "havuz" if o and o > 1.01 else "oran yok"
    c.execute("INSERT INTO gl (key, mac, lig, ko, kaynak, pazar, sec, cz, kaynak_sec, vk, t, mid, durum) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (key, f"{ev} - {dep}", lig, ko, kaynak, pz, s, cz, f"{A.PAZAR_AD.get(pazar, pazar)} {sec}", o, int(time.time()), mid,
               durum if o else f"oran yok: {neden}"))
    print(f"🛡 GARANTİ seçim {ev} - {dep} · {kaynak} {sec} -> {ad(pz, s, cz)} @{o or '-'} · {durum if o else neden}", flush=True)


def ad(pz, s, cz):
    return f"DNB {s}" if pz == "DNB" else f"{s} {cz:g}"


def kasa(c):
    net = c.execute("SELECT COALESCE(SUM(getiri - tutar), 0) FROM gk WHERE durum IN ('kazandı', 'kaybetti')").fetchone()[0]
    acik = c.execute("SELECT COALESCE(SUM(tutar), 0) FROM gk WHERE durum='açık'").fetchone()[0]
    return round(KASA0 + net, 2), round(acik, 2)


def tur(c):
    db(c)
    now = time.time()
    # 💰 10.000 €+ : maça ≤ 60 dk, yığılan tarafta 10.000 €+
    for mid, pz, sec, ko, lig, ev, dep in c.execute(
            "SELECT DISTINCT mid, pazar, sec, ko, lig, ev, dep FROM sinyal WHERE canli=0 AND h IS NULL").fetchall():
        k = A._ko(ko)
        if not k or not (0 < k.timestamp() - now <= 3600):
            continue
        sn = c.execute("SELECT oran, para FROM snap WHERE mid=? ORDER BY t DESC LIMIT 1", (mid,)).fetchone()
        if not sn:
            continue
        O, V = json.loads(sn[0]), json.loads(sn[1])
        top, R = A.analiz({"oran": O, "para": V})
        z = next((z for z in R if str(z["sec"]).lower() == str(sec).lower()), None)
        if z and z["fark"] >= A.MIN_FARK and top * z["pay"] >= 10000:
            gt = A.gecis_t(c, mid, z["sec"])                      # 09.12: para 10.000 €'yu son 1 saatte geçmiş olmalı
            if gt and gt >= k.timestamp() - A.SON_SAAT:
                ekle(c, mid, pz, z["sec"], ko, lig, ev, dep, "💰")
    # 🔄 GEL GEL : karşı taraf
    for mid, pz, ters, ko, lig, ev, dep in c.execute(
            "SELECT mid, pazar, ters, ko, lig, ev, dep FROM gelgel WHERE h IS NULL AND durum NOT IN ('geçmiş')").fetchall():
        ekle(c, mid, pz, ters, ko, lig, ev, dep, "🔄")
    # 09.12 kullanıcı: o günün (TR) havuzunda MIN_MAC (3) FARKLI maç olunca hemen kupon; mix (en az 1 Beraberlikte İade + 1 Alt/Üst);
    # aynı maçın iki seçimi aynı kupona girmez, öbürü sonraki kupona kalır. Başlayan maç havuzdan düşer (kuponsuz, karnede sayılır).
    H = c.execute("SELECT key, ko, vk, pazar, mac FROM gl WHERE durum='havuz'").fetchall()
    H = [(key, A._ko(ko), vk, pz, mac) for key, ko, vk, pz, mac in H if A._ko(ko)]
    for h in H:
        if h[1].timestamp() <= now:
            c.execute("UPDATE gl SET durum='kuponsuz' WHERE key=?", (h[0],))
    bugun = datetime.now(A.TR).date()
    H = sorted([h for h in H if h[1].timestamp() > now and h[1].astimezone(A.TR).date() == bugun], key=lambda h: h[1])
    while True:
        sec_, maclar = [], set()
        for tur_ in ("DNB", "AU"):                              # önce her türden en erken birer seçim (mix şartı)
            h = next((h for h in H if h[3] == tur_ and h[4] not in maclar), None)
            if h:
                sec_.append(h); maclar.add(h[4])
        for h in H:                                             # sonra en erken maçlarla 6'ya tamamla
            if len(sec_) >= MIN_MAC:
                break
            if h not in sec_ and h[4] not in maclar:
                sec_.append(h); maclar.add(h[4])
        mix = any(h[3] == "DNB" for h in sec_) and any(h[3] == "AU" for h in sec_)
        if len(sec_) < MIN_MAC or not mix or kasa(c)[0] - kasa(c)[1] < TUTAR:
            break
        oran = 1.0
        for h in sec_:
            oran *= h[2]
        cur = c.execute("INSERT INTO gk (t, n, oran, tutar, durum, getiri) VALUES (?,?,?,?, 'açık', 0)", (int(now), len(sec_), round(oran, 2), TUTAR))
        kid = cur.lastrowid
        for h in sec_:
            c.execute("UPDATE gl SET durum='kuponda', kupon=? WHERE key=?", (kid, h[0]))
        H = [h for h in H if h not in sec_]
        print(f"🛡 GARANTİ KUPON #{kid} · {len(sec_)} maç ({sum(h[3] == 'DNB' for h in sec_)} DNB + {sum(h[3] == 'AU' for h in sec_)} A/Ü) · "
              f"oran {oran:.2f} · {TUTAR} € · kasa {kasa(c)[0]} €", flush=True)
    # seçim sonuçları
    for key, mid, pz, s, cz in c.execute("SELECT g.key, g.mid, g.pazar, g.sec, g.cz FROM gl g WHERE g.sonuc IS NULL AND g.vk IS NOT NULL").fetchall():
        r = c.execute("SELECT h, a FROM sonuc WHERE mid=?", (mid,)).fetchone()
        if not r:
            continue
        h, a = r
        if pz == "DNB":
            sn = "iade" if h == a else ("kazandı" if (h > a) == (s == "1") else "kaybetti")
        else:
            sn = "kazandı" if ((h + a > cz) if s == "Üst" else (h + a < cz)) else "kaybetti"
        c.execute("UPDATE gl SET sonuc=?, h=?, a=? WHERE key=?", (sn, h, a, key))
    # kupon sonuçları
    for kid, tutar in c.execute("SELECT id, tutar FROM gk WHERE durum='açık'").fetchall():
        S = c.execute("SELECT sonuc, vk FROM gl WHERE kupon=?", (kid,)).fetchall()
        if any(s == "kaybetti" for s, _ in S):
            c.execute("UPDATE gk SET durum='kaybetti', getiri=0 WHERE id=?", (kid,))
        elif S and all(s is not None for s, _ in S):
            oran = 1.0
            for s, o in S:
                oran *= (1.0 if s == "iade" else o)
            c.execute("UPDATE gk SET durum='kazandı', getiri=?, oran=? WHERE id=?", (round(tutar * oran, 2), round(oran, 2), kid))
            print(f"🛡 GARANTİ KUPON #{kid} TUTTU · oran {oran:.2f} · +{tutar * oran - tutar:.2f} €", flush=True)
    c.commit()


def sayfa():
    if not A.os.path.exists(A.DB):
        return {}
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    try:
        kol = ("key", "mac", "lig", "ko", "kaynak", "pazar", "sec", "cz", "kaynak_sec", "vk", "t", "kupon", "durum", "sonuc", "h", "a")
        L = [dict(zip(kol, r)) for r in c.execute(f"SELECT {', '.join(kol)} FROM gl ORDER BY ko")]
        K = [dict(zip(("id", "t", "n", "oran", "tutar", "durum", "getiri"), r)) for r in c.execute("SELECT id, t, n, oran, tutar, durum, getiri FROM gk ORDER BY id DESC LIMIT 40")]
        ks, acik = kasa(c)
    except sqlite3.OperationalError:
        return {}
    finally:
        c.close()
    for x in L:
        k = A._ko(x["ko"])
        x["saat"] = k.astimezone(A.TR).strftime("%d.%m %H:%M") if k else "?"
        x["ad"] = ad(x["pazar"], x["sec"], x["cz"]) if x["pazar"] else "?"
    for k_ in K:
        k_["saat"] = datetime.fromtimestamp(k_["t"], A.TR).strftime("%d.%m %H:%M")
        k_["L"] = [x for x in L if x["kupon"] == k_["id"]]
    bugun = datetime.now(A.TR).date()
    havuz = [x for x in L if x["durum"] == "havuz" and A._ko(x["ko"]) and A._ko(x["ko"]).astimezone(A.TR).date() == bugun]
    yarin = [x for x in L if x["durum"] == "havuz" and x not in havuz]
    # seçim karnesi (oranı olan bütün seçimler, kupona girsin girmesin)
    kr = {}
    for x in L:
        if not x["sonuc"]:
            continue
        g = "DNB" if x["pazar"] == "DNB" else f"{x['sec']} {x['cz']:g}"
        for gg in (g, "HEPSİ", "💰 10.000 €+" if x["kaynak"] == "💰" else "🔄 Gel Gel"):
            r = kr.setdefault(gg, {"ad": gg, "n": 0, "w": 0, "i": 0, "o": 0.0})
            r["n"] += 1; r["w"] += x["sonuc"] == "kazandı"; r["i"] += x["sonuc"] == "iade"; r["o"] += x["vk"]
    for r in kr.values():
        r["yuz"] = round(100 * (r["w"] + r["i"]) / r["n"]); r["o"] = round(r["o"] / r["n"], 2)
    B = [k_ for k_ in K if k_["durum"] in ("kazandı", "kaybetti")]
    net = round(ks - KASA0, 2)
    return {"kasa": ks, "acik": acik, "net": net, "net_v": round(net * (1 - VERGI), 2) if net > 0 else net,
            "havuz": havuz, "yarin": yarin, "havuz_oran": round(__import__("math").prod(x["vk"] for x in havuz), 2) if havuz else None,
            "K": K, "kn": len(B), "kw": sum(1 for k_ in B if k_["durum"] == "kazandı"),
            "karne": sorted(kr.values(), key=lambda r: (r["ad"] != "HEPSİ", -r["n"])),
            "max_n": max((k_["n"] for k_ in K), default=0), "MIN": MIN_MAC, "TUTAR": TUTAR, "KASA0": KASA0}
