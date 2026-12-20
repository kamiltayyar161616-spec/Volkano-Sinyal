"""SAHA BASKET (20.12 kullanıcı): iddaa'daki BÜTÜN canlı basket maçlarında Alt/Üst baremlerini izler — SADECE KAYIT (bahis yok).
Her ~25 sn: maç sonu toplam (st 114), ev/dep takım toplamı (619/620), yarı/çeyrek toplamı (869/870) — her pazarın ANA baremi
(Alt/Üst oranları birbirine en yakın çizgi). Kısa sürede (≤75 sn) ana barem eşikten fazla oynarsa SİNYAL:
  maç toplamı ≥4 sayı · takım/yarı toplamı ≥3 sayı · güç = aynı anda oynayan pazar sayısı (futboldaki 3+ sinyal gibi) · yön düşüş/çıkış.
Maç canlı listeden çıkınca son görülen skorla sonuçlandırılır. Veri: data/basket.db · özet: data/basket_ozet.json (SAHA /basket okur)."""
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
import ucuz_bot as U  # noqa: E402  (iddaa oturumu: U.SI)

DB = os.path.join(KOK, "data", "basket.db")
OZET = os.path.join(KOK, "data", "basket_ozet.json")
EVENTS = "https://sportsbookv2.iddaa.com/sportsbook/events?st=2&type=0&version=0&live=true"
DETAY = "https://sportsbookv2.iddaa.com/sportsbook/event/{}"
TR = timezone(timedelta(hours=3))
TUR_SN = 25
PAZAR = {114: ("Maç toplamı", 4.0), 619: ("Ev toplamı", 3.0), 620: ("Dep toplamı", 3.0), 869: ("Yarı/çeyrek toplamı", 3.0),
         870: ("Yarı/çeyrek toplamı 2", 3.0)}
PENCERE = 75          # sn: bu kadar önceki ana baremle karşılaştır
TEKRAR = 120          # sn: aynı maçta aynı yönde yeni sinyal için bekleme
BITTI_SN = 600        # sn: canlı listeden bu kadar süre kaybolan maç biter
H, SON_SIN = {}, {}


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
    return c


def num(x):
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None


def skor(sc):
    try:
        return int((sc.get("ht") or {}).get("c") or 0), int((sc.get("at") or {}).get("c") or 0)
    except Exception:
        return None, None


def ana_baremler(d):
    """{st: (ana barem, Alt, Üst)} + maç toplamı merdiveni {barem: [Alt, Üst]}"""
    G, mer = {}, {}
    for m in d.get("m", []) or []:
        st = m.get("st")
        if st not in PAZAR or m.get("s") != 1:
            continue
        L = num(m.get("sov"))
        o = {str(x.get("n")).strip(): num(x.get("odd")) for x in (m.get("o") or [])}
        a, u = o.get("Alt"), o.get("Üst")
        if L is None or not a or not u:
            continue
        G.setdefault(st, []).append((abs(a - u), L, a, u))
        if st == 114:
            mer[str(L)] = [a, u]
    return {st: min(v)[1:] for st, v in G.items()}, mer


def tur(c):
    now = int(time.time())
    E = U.SI.get(EVENTS, timeout=15).json().get("data", {}).get("events", []) or []
    E = [e for e in E if e.get("il")]
    canli = 0
    for e in E:
        iid = e.get("i")
        try:
            d = U.SI.get(DETAY.format(iid), timeout=10).json().get("data") or {}
        except Exception:
            continue
        sc = d.get("sc") or {}
        se, sd = skor(sc)
        if se is None:
            continue
        A, mer = ana_baremler(d)
        if not A:
            continue
        canli += 1
        mac, lig = f"{e.get('hn')} - {e.get('an')}", str(e.get("ci") or e.get("cn") or "")
        dk = str(sc.get("min") or sc.get("t") or sc.get("p") or "")
        c.execute("INSERT INTO olay (iid, mac, lig, ilk_t, son_t, se, sd, sc) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(iid) DO UPDATE SET son_t=excluded.son_t, se=excluded.se, sd=excluded.sd, sc=excluded.sc, bitti=0",
                  (iid, mac, lig, now, now, se, sd, json.dumps(sc, ensure_ascii=False)[:2000]))
        L = H.setdefault(iid, [])
        if not L or L[-1][3] != A:
            c.execute("INSERT INTO an VALUES (?,?,?,?,?,?,?)", (iid, now, se, sd, dk, json.dumps({str(k): v for k, v in A.items()}), json.dumps(mer)))
        L.append((now, se, sd, A))
        while L and now - L[0][0] > 300:
            L.pop(0)
        eski = [x for x in L if 40 <= now - x[0] <= PENCERE] or [x for x in L if now - x[0] > PENCERE][-1:]
        if not eski:
            continue
        t0, se0, sd0, A0 = eski[0]
        hareket = {}
        for st, (lam, esik) in PAZAR.items():
            if st in A and st in A0:
                dl = A[st][0] - A0[st][0]
                if abs(dl) >= esik:
                    hareket[str(st)] = {"ad": lam, "eski": A0[st][0], "yeni": A[st][0], "delta": round(dl, 1)}
        if not hareket or ("114" not in hareket and len(hareket) < 2):
            continue
        yon = "çıkış" if sum(1 if v["delta"] > 0 else -1 for v in hareket.values()) > 0 else "düşüş"
        ss = SON_SIN.get(iid)
        if ss and ss[1] == yon and now - ss[0] < TEKRAR:
            continue
        SON_SIN[iid] = (now, yon)
        m114 = hareket.get("114") or {"eski": (A0.get(114) or [None])[0], "yeni": (A.get(114) or [None])[0], "delta": None}
        pp = (se + sd) - (se0 + sd0)
        c.execute("INSERT INTO sinyal (iid, t, mac, lig, dk, se, sd, yon, guc, ana_eski, ana_yeni, delta, puan_pencere, js) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (iid, now, mac, lig, dk, se, sd, yon, len(hareket), m114["eski"], m114["yeni"], m114["delta"], pp, json.dumps(hareket, ensure_ascii=False)))
        log(f"🏀 SİNYAL {mac} | {dk} {se}-{sd} | {yon} · güç {len(hareket)} · toplam {m114['eski']}→{m114['yeni']} · pencerede {pp} sayı")
        time.sleep(0.05)
    # biten maçlar: canlı listeden BITTI_SN kaybolan -> son görülen skorla sinyalleri sonuçlandır
    for iid, se, sd in c.execute("SELECT iid, se, sd FROM olay WHERE bitti=0 AND son_t < ?", (now - BITTI_SN,)).fetchall():
        c.execute("UPDATE sinyal SET son_se=?, son_sd=?, sonuc_t=? WHERE iid=? AND sonuc_t IS NULL", (se, sd, now, iid))
        c.execute("UPDATE olay SET bitti=1 WHERE iid=?", (iid,))
        H.pop(iid, None); SON_SIN.pop(iid, None)
    c.commit()
    return len(E), canli


def tut(s):
    if s["son_se"] is None or s["ana_yeni"] is None:
        return None, None
    top = s["son_se"] + s["son_sd"]
    if s["yon"] == "düşüş":
        return top < s["ana_yeni"], (top < s["ana_eski"] if s["ana_eski"] is not None else None)
    return top > s["ana_yeni"], (top > s["ana_eski"] if s["ana_eski"] is not None else None)


def ozet(c, n_ev, n_canli):
    c.row_factory = sqlite3.Row
    S = [dict(r) for r in c.execute("SELECT * FROM sinyal ORDER BY t DESC LIMIT 2000")]
    c.row_factory = None
    now = time.time()
    for s in S:
        s["saat"] = datetime.fromtimestamp(s["t"], TR).strftime("%d.%m %H:%M")
        s["tut_yeni"], s["tut_eski"] = tut(s)
        s["hareket"] = json.loads(s.pop("js") or "{}")
    G = {}
    for s in S:
        if s["tut_yeni"] is None:
            continue
        k = (("3+" if s["guc"] >= 3 else str(s["guc"])), s["yon"])
        z = G.setdefault(k, {"guc": k[0], "yon": k[1], "n": 0, "yeni": 0, "eski": 0})
        z["n"] += 1; z["yeni"] += bool(s["tut_yeni"]); z["eski"] += bool(s["tut_eski"])
    out = {"at": int(now), "canli_mac": n_canli, "iddaa_basket": n_ev,
           "canli": [s for s in S if now - s["t"] <= 1800 and s["sonuc_t"] is None][:40],
           "gecmis": [s for s in S if s["sonuc_t"] is not None][:60],
           "basari": sorted(G.values(), key=lambda z: (z["guc"], z["yon"]), reverse=True),
           "toplam": {"sinyal": len(S), "biten": sum(1 for s in S if s["sonuc_t"])}}
    json.dump(out, open(OZET + ".tmp", "w"), ensure_ascii=False); os.replace(OZET + ".tmp", OZET)


def calis():
    c = db()
    log("BASKET başladı · iddaa canlı basket · ana barem hareketi · tur", TUR_SN, "sn · bahis yok")
    n = 0
    while True:
        t0 = time.time()
        try:
            a, b = tur(c); n += 1
            ozet(c, a, b)
            if n % 20 == 1:
                log(f"iddaa canlı basket {a} · izlenen {b} · tur {time.time() - t0:.0f} sn")
        except Exception as ex:
            log("HATA", type(ex).__name__, str(ex)[:200]); time.sleep(10)
        time.sleep(max(3, TUR_SN - (time.time() - t0)))


if __name__ == "__main__":
    calis()
