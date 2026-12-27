"""25.12 kullanıcı: Uzlaşı'nın iddaa versiyonu — iddaa canlıda bir seçeneği 10+ büronun (7M bürolar + 1xBet + Volkano) marjsız
uzlaşısına göre belirgin şekilde KISARSA (iddaa'nın marjsız ihtimali uzlaşıdan yüksek) -> "iddaa biliyor" sinyali.
Gerekçe: iddaa canlı oranları veri sağlayıcının modeli; Ucuz A/Ü / İddaa Sinyal'de iddaa'nın ucuz verdiği gol gerçekten geldi.
Sadece okur/kaydeder; bahis yok. Karne: tuttu vs uzlaşı beklentisi, iddaa oranıyla (vergisiz) ve Volkano MS oranıyla (vergi toplamdan).
  python3 iddaa_uzlasi.py tara    tek tur, ekrana
  python3 iddaa_uzlasi.py calis   sürekli (TUR_SN) — data/iddaa_uzlasi.db
  python3 iddaa_uzlasi.py rapor   karne"""
import json
import os
import sqlite3
import sys
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from statistics import mean, median

import cok_buro as CB
import istat_ajan as IS
import m7
import pin_canli as PC

KOK = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(KOK, "data", "iddaa_uzlasi.db")
SON = os.path.join(KOK, "data", "iddaa_uzlasi_son.json")
TR = timezone(timedelta(hours=3))
URL = "https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=1&version=0"
DET = "https://sportsbookv2.iddaa.com/sportsbook/event/{}"
TUR_SN = 60
MIN_BURO = 10            # uzlaşıdaki büro sayısı (1xBet + Volkano dahil)
MIN_BURO_AU = 6
TAZE = 150               # büronun son canlı kaydı en fazla 150 sn eski
FARK = 0.10              # iddaa marjsız ihtimali uzlaşının en az %10 üstünde (= iddaa o seçeneği kısmış)
AYRIK = 0.07             # MS: diğer seçeneklerden en az 7 puan fazla
MAX_FARK = 0.60          # bundan büyük fark = bayat/kapalı pazar -> atla
MIN_ORAN, MAX_ORAN = 1.30, 8.0
SON_DK = 90


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS s (mid INTEGER, iid INTEGER, pazar TEXT, sec TEXT, t INTEGER, mac TEXT, lig TEXT, dk TEXT,
                 g1 INTEGER, g2 INTEGER, idd REAL, adil REAL, fark REAL, ayrik REAL, n INTEGER, vk REAL, detay TEXT, h INTEGER, a INTEGER,
                 PRIMARY KEY (mid, pazar, sec, g1, g2))""")
    return c


def _get(u):
    r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(r, timeout=20) as f:
        return json.loads(f.read().decode("utf-8"))


def _novig(*o):
    if not all(o) or any(v <= 1.0 for v in o):
        return None
    q = [1 / v for v in o]
    return [v / sum(q) for v in q]


def _pazar(e):
    P = {}
    for m in e.get("m", []):
        if m.get("s") not in (None, 1):
            continue
        o = {}
        for x in m.get("o", []):
            try:
                o[str(x.get("n")).strip()] = float(x.get("odd"))
            except (TypeError, ValueError):
                pass
        if m.get("st") == 4 and all(o.get(k, 0) > 1 for k in ("1", "0", "2")):
            P["ms"] = (o["1"], o["0"], o["2"])
        elif m.get("st") == 14 and o.get("Üst", 0) > 1 and o.get("Alt", 0) > 1:
            try:
                P.setdefault("au", []).append((float(m["sov"]), o["Üst"], o["Alt"]))
            except (KeyError, TypeError, ValueError):
                pass
    return P


def iddaa_liste():
    E = _get(URL).get("data", {}).get("events", [])
    now = time.time()
    return [{"i": e["i"], "ev": e.get("hn") or "", "dep": e.get("an") or "", "p": _pazar(e)}
            for e in E if e.get("sid") == 1 and e.get("d") and float(e["d"]) / (1000 if float(e["d"]) > 1e12 else 1) < now]


ESL = {}


def esle(mid, ta, tb, L):
    if mid in ESL and any(x["i"] == ESL[mid] for x in L):
        return next(x for x in L if x["i"] == ESL[mid])
    best = None
    for x in L:
        s1, s2 = IS._benz(ta, x["ev"]), IS._benz(tb, x["dep"])
        if s1 >= 0.5 and s2 >= 0.5 and (not best or s1 + s2 > best[0]):
            best = (s1 + s2, x)
    if best:
        ESL[mid] = best[1]["i"]
        return best[1]
    return None


def _vk_ms(iid, mac, skor):
    """27.12: Volkano CANLI MS — botun canlı yolu (vk_canli._vk_betradar, iddaa iid -> Betradar no). Pazar '1' = 1/X/2.
    (25-26.12'deki isimle yol maç önü oranı veriyordu: iddaa 1.36 iken Volkano 2.9)"""
    try:
        if not iid:
            return None
        import vk_canli as K
        pz, e, m = K._vk_betradar({"mac": mac, "iid": iid, "g1": skor[0], "g2": skor[1], "key": f"{iid}|uzlasi"})
        ms = ((pz or {}).get("1") or {}).get("") or {}
        od = {k: (ms.get(k) or {}).get("od") for k in ("1", "X", "2")}
        if all(od.values()):
            return (float(od["1"]), float(od["X"]), float(od["2"]))
    except Exception:
        pass
    return None


def iddaa_detay(iid):
    """skor + taze MS / Alt-Üst (sinyal teyidi için)"""
    d = _get(DET.format(iid)).get("data") or {}
    sc = d.get("sc") or {}
    try:
        g = (int((sc.get("ht") or {}).get("c") or 0), int((sc.get("at") or {}).get("c") or 0))
    except (TypeError, ValueError):
        g = None
    return g, _pazar(d)


def mac_incele(i, x, L, c7=None):
    ta, tb, mn = m7.ad(i, c7)
    if not (ta or "").strip() or not (tb or "").strip():
        return None
    dks = m7.dakika(x)
    if dks.startswith("90") or (dks[:2].isdigit() and int(dks[:2]) >= SON_DK):
        return None
    e = esle(i, ta, tb, L)
    if not e or not e["p"]:
        return None
    skor = (x["ev"], x["dep"]); gol = sum(skor)
    out = {"mid": i, "iid": e["i"], "mac": f"{ta} - {tb}", "lig": mn, "dk": dks, "skor": skor, "S": [], "ms": None, "au": None}
    H = CB.son_noktalar(CB.HDA, i, ("p1", "p2", "p3"), skor)
    PR = {}
    for b, (yas, o1, ox, o2) in H.items():
        if yas <= TAZE and min(o1, ox, o2) > 1:
            PR[b] = _novig(o1, ox, o2)
    vk = _vk_ms(e["i"], f"{ta} - {tb}", skor)
    if vk:
        PR["Volkano"] = _novig(*vk)
    PR = {b: v for b, v in PR.items() if v}
    io = e["p"].get("ms")
    if io and len(PR) >= MIN_BURO:
        p = [mean(z[k] for z in PR.values()) for k in range(3)]
        q = _novig(*io)
        d = [q[k] / p[k] - 1 for k in range(3)]
        k = max(range(3), key=lambda j: d[j]); diger = max(d[j] for j in range(3) if j != k)
        out["ms"] = {"idd": list(io), "adil": [round(1 / v, 2) for v in p], "fark": [round(100 * v, 1) for v in d], "n": len(PR)}
        if FARK <= d[k] <= MAX_FARK and d[k] - diger >= AYRIK and MIN_ORAN <= io[k] <= MAX_ORAN:
            out["S"].append(["MS", "1X2"[k], io[k], 1 / p[k], d[k], d[k] - diger, len(PR), vk[k] if vk else None, {"fark": out["ms"]["fark"], "adil": out["ms"]["adil"], "idd": list(io)}])
    AUL = e["p"].get("au") or []
    if AUL:
        O = CB.son_noktalar(CB.OU, i, ("p3", "p1", "p2"), skor)
        LM = []
        for b, (yas, cz, u, a_) in O.items():
            if yas <= TAZE and u > 1 and a_ > 1:
                try:
                    LM.append(PC._lam(cz, gol, u, a_))
                except Exception:
                    pass
        if len(LM) >= MIN_BURO_AU:
            lam = median(LM)
            ana = min(AUL, key=lambda z: abs(z[1] - z[2]))           # iddaa'nın ana çizgisi: Üst/Alt oranı en dengeli
            for cz, ou, oa in [ana]:
                if not (abs(cz * 2 - round(cz * 2)) < 1e-9 and round(cz * 2) % 2 == 1) or cz <= gol:
                    continue
                try:
                    pu = 1 / PC._ust_adil(cz, gol, lam)
                except Exception:
                    continue
                q = _novig(ou, oa)
                if not q or not 0.02 < pu < 0.98:
                    continue
                du, da = q[0] / pu - 1, q[1] / (1 - pu) - 1
                out["au"] = {"cz": cz, "idd": [ou, oa], "adil": [round(1 / pu, 2), round(1 / (1 - pu), 2)], "fark": [round(100 * du, 1), round(100 * da, 1)], "lam": round(lam, 2), "n": len(LM)}
                sec, dd, oo, ad = ("Üst", du, ou, 1 / pu) if du > da else ("Alt", da, oa, 1 / (1 - pu))
                if FARK <= dd <= MAX_FARK and MIN_ORAN <= oo <= MAX_ORAN:
                    out["S"].append(["AU", f"{cz:g} {sec}", oo, ad, dd, abs(du - da), len(LM), None, {"lam": round(lam, 2), "fark": out["au"]["fark"]}])
    if out["S"]:                                                       # teyit: iddaa detayında skor aynı ve oran hâlâ açık
        try:
            g, P2 = iddaa_detay(e["i"])
        except Exception:
            g, P2 = None, {}
        if g != skor:
            out["S"] = []
        else:
            T = []
            for z in out["S"]:
                if z[0] == "MS" and P2.get("ms"):
                    z[2] = P2["ms"]["1X2".index(z[1])]
                    T.append(z)
                elif z[0] == "AU":
                    cz = float(z[1].split()[0]); m_ = next((w for w in P2.get("au") or [] if abs(w[0] - cz) < 1e-9), None)
                    if m_:
                        z[2] = m_[1] if z[1].endswith("Üst") else m_[2]
                        T.append(z)
            out["S"] = [z for z in T if z[2] and z[2] > 1]
    return out


def tur(kaydet=None):
    P = m7.program()
    Lm = [(i, x) for i, x in P.items() if x["durum"] in (1, 2, 3)]
    try:
        L = iddaa_liste()
    except Exception as ex:
        print("iddaa liste hata", ex, flush=True)
        return P
    c7 = m7._db()
    try:
        for i, _ in Lm:                                  # adlar önceden (sqlite tek iş parçacığında), sonra paralel
            try:
                m7.ad(i, c7)
            except Exception:
                pass
    finally:
        c7.close()

    def f(ix):
        try:
            return mac_incele(ix[0], ix[1], L)
        except Exception:
            return None
    with ThreadPoolExecutor(6) as ex:
        R = [r for r in ex.map(f, Lm) if r]
    now = int(time.time())
    for r in R:
        for pz, sec, io, adil, fark, ayr, n, vk, det in r["S"]:
            print(f"🚨 {r['mac'][:34]:<34} {r['dk']:>4}' {r['skor'][0]}-{r['skor'][1]} | {pz} {sec}: iddaa {io} · uzlaşı adil {adil:.2f} · iddaa kısmış %{100 * fark:.0f} · {n} büro", flush=True)
            if kaydet is not None:
                kaydet.execute("INSERT OR IGNORE INTO s (mid, iid, pazar, sec, t, mac, lig, dk, g1, g2, idd, adil, fark, ayrik, n, vk, detay) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               (r["mid"], r["iid"], pz, sec, now, r["mac"], r["lig"], str(r["dk"]), r["skor"][0], r["skor"][1], io, round(adil, 3),
                                round(fark, 4), round(ayr, 4), n, vk, json.dumps(det)))
    if kaydet is not None:
        kaydet.commit()
        try:
            tmp = SON + ".tmp"
            json.dump({"t": now, "canli": len(Lm), "iddaa": len(L), "M": R}, open(tmp, "w"), ensure_ascii=False)
            os.replace(tmp, SON)
        except Exception:
            pass
    print(f"{datetime.now(TR):%H:%M:%S} · 7M canlı {len(Lm)} · iddaa canlı {len(L)} · eşleşen {len(R)} · uzlaşılı MS {sum(1 for r in R if r['ms'])} · A/Ü {sum(1 for r in R if r['au'])} · sinyal {sum(len(r['S']) for r in R)}", flush=True)
    return P


def sonuclandir(c, P):
    for (mid,) in c.execute("SELECT DISTINCT mid FROM s WHERE h IS NULL").fetchall():
        x = P.get(mid)
        if x and x["durum"] == 4:
            c.execute("UPDATE s SET h=?, a=? WHERE mid=?", (x["ev"], x["dep"], mid))
    c.commit()


def kazandi(pz, sec, h, a):
    if pz == "MS":
        return {"1": h > a, "X": h == a, "2": h < a}[sec]
    L, yon = sec.split()
    return (h + a > float(L)) if yon == "Üst" else (h + a < float(L))


def karne(B):
    K = []
    for ad, f in (("Hepsi", lambda r: True), ("Maç sonucu", lambda r: r[0] == "MS"), ("Alt / Üst", lambda r: r[0] == "AU"),
                  ("Kısma %10-20", lambda r: r[4] < .20), ("Kısma %20+", lambda r: r[4] >= .20),
                  ("MS favori (iddaa < 2.00)", lambda r: r[0] == "MS" and r[2] < 2), ("MS X", lambda r: r[0] == "MS" and r[1] == "X")):
        X = [r for r in B if f(r)]
        if not X:
            continue
        w = sum(1 for r in X if kazandi(r[0], r[1], r[5], r[6]))
        net = sum((r[2] - 1) if kazandi(r[0], r[1], r[5], r[6]) else -1 for r in X)
        V = [r for r in X if r[7]]
        vn = sum((r[7] - 1) if kazandi(r[0], r[1], r[5], r[6]) else -1 for r in V)
        vn = vn * 0.88 if vn > 0 else vn
        K.append({"ad": ad, "n": len(X), "w": w, "yuz": round(100 * w / len(X)), "bek": round(100 * sum(1 / r[3] for r in X) / len(X)),
                  "net": round(net, 2), "roi": round(100 * net / len(X), 1), "vn": len(V), "vnet": round(vn, 2), "vroi": round(100 * vn / len(V), 1) if V else None})
    return K


def rapor():
    c = db()
    R = c.execute("SELECT pazar, sec, idd, adil, fark, h, a, vk, mac FROM s").fetchall()
    B = [r for r in R if r[5] is not None]
    print(f"sinyal {len(R)} · biten {len(B)}")
    for k in karne(B):
        print(f"  {k['ad']:<26} {k['n']:>4} · tuttu %{k['yuz']} (uzlaşı bekl. %{k['bek']}) · iddaa ROI {k['roi']:+.1f}%" + (f" · Volkano ({k['vn']}) ROI {k['vroi']:+.1f}%" if k["vroi"] is not None else ""))


def sayfa():
    out = {"karne": [], "G": [], "B": [], "yas": None, "canli": 0, "iddaa": 0, "eslesen": 0, "simdi": 0, "bekleyen": 0}
    simdi = {}
    try:
        d = json.load(open(SON))
        out["yas"] = int(time.time() - d.get("t", 0)); out["canli"] = d.get("canli", 0); out["iddaa"] = d.get("iddaa", 0)
        out["eslesen"] = len(d.get("M") or []); out["simdi"] = sum(len(m.get("S") or []) for m in d.get("M") or [])
        simdi = {m["mac"]: m for m in d.get("M") or []}
    except Exception:
        pass
    if not os.path.exists(DB):
        return out
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
    try:
        R = c.execute("SELECT pazar, sec, idd, adil, fark, h, a, vk, mac, g1, g2, dk, t, lig, n FROM s ORDER BY t DESC").fetchall()
    finally:
        c.close()
    B = [r for r in R if r[5] is not None]
    out["bekleyen"] = len(R) - len(B)
    out["karne"] = karne(B)
    ne = lambda pz, sec: ({"1": "Ev sahibi kazanır (1)", "X": "Beraberlik (X)", "2": "Deplasman kazanır (2)"}[sec] if pz == "MS"
                          else (lambda L, y: f"{L} {y} ({int(float(L) + .5)}+ gol)" if y == "Üst" else f"{L} {y} (en çok {int(float(L) - .5)} gol)")(*sec.split()))
    for r in B[:150]:
        out["B"].append({"mac": r[8], "lig": r[13], "ne": ne(r[0], r[1]), "idd": r[2], "adil": round(r[3], 2), "fark": round(100 * r[4]), "vk": r[7],
                         "an": f"{r[9]}-{r[10]}", "dk": r[11], "son": f"{r[5]}-{r[6]}", "ok": kazandi(r[0], r[1], r[5], r[6]),
                         "saat": datetime.fromtimestamp(r[12], TR).strftime("%d.%m %H:%M")})
    G = {}
    for r in R:                                                  # sinyal maç bitene kadar görünür (son 6 sa)
        if r[5] is not None or r[12] < time.time() - 6 * 3600:
            continue
        g = G.setdefault(r[8], {"mac": r[8], "lig": r[13], "S": [], "simdi": None, "t": r[12]})
        g["S"].append({"ne": ne(r[0], r[1]), "idd": r[2], "adil": round(r[3], 2), "fark": round(100 * r[4]), "vk": r[7], "an": f"{r[9]}-{r[10]}",
                       "dk": r[11], "saat": datetime.fromtimestamp(r[12], TR).strftime("%H:%M"), "n": r[14]})
        m = simdi.get(r[8])
        if m:
            g["simdi"] = {"dk": m["dk"], "skor": f"{m['skor'][0]}-{m['skor'][1]}"}
    out["G"] = sorted(G.values(), key=lambda g: -g["t"])
    return out


def calis():
    c = db()
    while True:
        t0 = time.time()
        try:
            P = tur(c)
            sonuclandir(c, P)
        except Exception:
            traceback.print_exc()
        time.sleep(max(10, TUR_SN - (time.time() - t0)))


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "tara"
    {"tara": lambda: tur(), "calis": calis, "rapor": rapor}[k]()
