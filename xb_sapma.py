"""07.12 kullanıcı (Araz–Qarabağ 1-0 -> 1-2): 1xBet canlıda piyasadan AYRIŞIRSA — bir tarafı en az 10 büronun (7M bürolar + Volkano)
marjsız uzlaşısına göre belirgin şekilde KISARSA — o taraf "1xBet biliyor" sinyali. Sadece okur/kaydeder; bahis yok.
Kaynak: 7M canlı (_hda.js 1X2, _ou.js ana Alt/Üst) — '1xbet' bloğu karşı taraf, kalan bürolar uzlaşı; Volkano MS (joe) uzlaşıya eklenir.
Sinyal (MS): 1xBet'in en çok kıstığı seçenek, uzlaşı adilinden en az %SAP_MIN aşağıda VE diğer seçeneklere göre en az %AYRIK fazla kısılmış.
Sinyal (Alt/Üst): 1xBet'in ana çizgisinde Üst ile Alt'ın kısılma farkı en az %AYRIK (çizgi x.5 ise sonuçlanır).
  python3 xb_sapma.py tara     tek tur, ekrana
  python3 xb_sapma.py calis    sürekli (TUR_SN), sinyalleri data/xb_sapma.db'ye yazar, biten maçları sonuçlandırır
  python3 xb_sapma.py rapor    biten sinyallerin karnesi (1xBet oranıyla ROI)"""
import json
import re
import os
import sqlite3
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from statistics import mean, median

import cok_buro as CB
import m7
import pin_canli as PC

KOK = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(KOK, "data", "xb_sapma.db")
TR = timezone(timedelta(hours=3))
XB_AD = "1xbet"
MIN_BURO = 10            # 1xBet hariç uzlaşıdaki büro sayısı (Volkano dahil)
SAP_MIN = 0.08           # 1xBet en çok kıstığı seçenekte uzlaşı adilinin en az %8 altında
AYRIK = 0.07             # ... ve diğer seçeneklerdeki kısıntıdan en az 7 puan fazla
TUR_SN = 90
ES_ZAMAN = 90            # uzlaşıya sadece 1xBet kaydıyla en fazla 90 sn farklı zamanda güncellenmiş bürolar girer
XB_TAZE = 150            # 1xBet'in 7M kaydı en fazla 150 sn eski
MAX_ARTI = 0.10          # 1xBet herhangi bir seçenekte adilin %10+ üstünde ise veri bayat/uyumsuz -> maç atlanır
MAX_ORAN = 6.0
MIN_ORAN = 1.30          # çok kısa oranlarda (1.10 vs 1.20) marj farkı doğal, sinyal sayılmaz
SON_DK = 90              # 07.12 kullanıcı: sinyaller 90. dakikaya kadar (90+ uzatmada yok)
SON = os.path.join(KOK, "data", "xb_sapma_son.json")      # SAHA 'Uzlaşı' sekmesi: son turun bütün maçları


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS s (mid INTEGER, pazar TEXT, sec TEXT, t INTEGER, mac TEXT, lig TEXT, dk TEXT, g1 INTEGER, g2 INTEGER,
                 xb REAL, adil REAL, sap REAL, ayrik REAL, n INTEGER, vk REAL, detay TEXT, h INTEGER, a INTEGER,
                 PRIMARY KEY (mid, pazar, sec, g1, g2))""")
    return c


def _vk_ms(ta, tb, ko):
    try:
        import joe
        ms = (((joe._vk_pazarlar(ta, tb, ko.timestamp()) or {}).get("1") or {}).get("")) or {}
        if all(ms.get(k) for k in ("1", "X", "2")):
            return (float(ms["1"]), float(ms["X"]), float(ms["2"]))
    except Exception:
        pass
    return None


def mac_incele(i, x, c7=None):
    """bir canlı maç -> sinyal listesi + özet"""
    ta, tb, mn = m7.ad(i, c7)
    if not (ta or "").strip() or not (tb or "").strip():   # adı çözülemeyen maç: kartta "-" görünüyordu
        return None
    dks = m7.dakika(x)
    if dks.startswith("90") or (dks[:2].isdigit() and int(dks[:2]) >= SON_DK):
        return None
    skor = (x["ev"], x["dep"]); gol = sum(skor)
    H = CB.son_noktalar(CB.HDA, i, ("p1", "p2", "p3"), skor)
    xh = H.pop(XB_AD, None)
    if not xh or xh[0] > XB_TAZE:
        return None
    PR = {}
    for b, (yas, o1, ox, o2) in H.items():
        if min(o1, ox, o2) > 1 and abs(yas - xh[0]) <= ES_ZAMAN:
            t = 1 / o1 + 1 / ox + 1 / o2
            PR[b] = (1 / o1 / t, 1 / ox / t, 1 / o2 / t)
    if len(PR) < MIN_BURO - 1:                         # Volkano en fazla 1 ekler
        return None
    vk = _vk_ms(ta, tb, x["ko"]) if x.get("ko") else None
    if vk:
        t = sum(1 / v for v in vk)
        PR["Volkano"] = tuple(1 / v / t for v in vk)
    if len(PR) < MIN_BURO:
        return None
    p = [mean(z[k] for z in PR.values()) for k in range(3)]
    xo = xh[1:4]
    sap = [xo[k] * p[k] - 1 for k in range(3)]          # 1xBet / adil - 1
    if max(sap) > MAX_ARTI:                             # 1xBet bir seçenekte uzlaşıdan çok yüksek: zaman/skor uyumsuzluğu
        return None
    S = []
    AU = None
    k = min(range(3), key=lambda j: sap[j])
    diger = max(sap[j] for j in range(3) if j != k)
    if sap[k] <= -SAP_MIN and diger - sap[k] >= AYRIK and MIN_ORAN <= xo[k] <= MAX_ORAN:
        S.append(("MS", "1X2"[k], xo[k], 1 / p[k], sap[k], diger - sap[k], vk[k] if vk else None,
                  {"sap": [round(v, 3) for v in sap], "xb": xo, "adil": [round(1 / v, 2) for v in p]}))
    # Alt/Üst: uzlaşı λ (1xBet hariç) -> 1xBet'in kendi ana çizgisi için adil
    O = CB.son_noktalar(CB.OU, i, ("p3", "p1", "p2"), skor)
    xou = O.pop(XB_AD, None)
    if xou and xou[0] > XB_TAZE:
        xou = None
    LM = []
    for b, (yas, cz, u, a_) in O.items():
        if u > 1 and a_ > 1 and xou and abs(yas - xou[0]) <= ES_ZAMAN:
            try:
                LM.append(PC._lam(cz, gol, u, a_))
            except Exception:
                pass
    if S and S[0][0] == "MS":                            # 09.12 kullanıcı: MS sinyali "gol habercisi mi" testi için piyasanın beklediği kalan gol (λ)
        L2 = []
        for b, (yas, cz, u, a_) in O.items():
            if u > 1 and a_ > 1:
                try:
                    L2.append(PC._lam(cz, gol, u, a_))
                except Exception:
                    pass
        if len(L2) >= 3:
            S[0][7]["lam"] = round(median(L2), 2)
    if xou and len(LM) >= MIN_BURO - 1:
        lam = median(LM); _, cz, xu, xa = xou
        try:
            au = PC._ust_adil(cz, gol, lam)
            pu = 1 / au
            aa = 1 / (1 - pu) if abs(cz * 2 - round(cz * 2)) < 1e-9 and round(cz * 2) % 2 == 1 else None
        except Exception:
            au = aa = None
        if au and aa:
            su, sa = xu / au - 1, xa / aa - 1
            AU = {"cz": cz, "xu": xu, "xa": xa, "au": round(au, 2), "aa": round(aa, 2), "su": round(100 * su, 1), "sa": round(100 * sa, 1), "lam": round(lam, 2)}
            if min(su, sa) <= -SAP_MIN * 0.75 and abs(su - sa) >= AYRIK and max(su, sa) <= MAX_ARTI \
                    and (xu if su < sa else xa) >= MIN_ORAN:
                sec = "Üst" if su < sa else "Alt"
                S.append(("AU", f"{cz:g} {sec}", xu if sec == "Üst" else xa, au if sec == "Üst" else aa, min(su, sa), abs(su - sa), None,
                          {"lam": round(lam, 2), "su": round(su, 3), "sa": round(sa, 3), "n": len(LM)}))
    return {"mid": i, "mac": f"{ta} - {tb}", "lig": mn, "dk": m7.dakika(x), "skor": skor, "n": len(PR), "vk": bool(vk),
            "sap": [round(100 * v, 1) for v in sap], "S": S, "xb": list(xo), "adil": [round(1 / v, 2) for v in p],
            "vk_ms": list(vk) if vk else None, "au": AU, "ayrik": round(100 * (max(sap) - min(sap)), 1)}


def tur(kaydet=None):
    P = m7.program()
    L = [(i, x) for i, x in P.items() if x["durum"] in (1, 2, 3)]
    c7 = m7._db()
    try:
        for i, _ in L:                                   # adlar önceden (sqlite tek iş parçacığında)
            try:
                m7.ad(i, c7)
            except Exception:
                pass
    finally:
        c7.close()
    def f(ix):
        try:
            return mac_incele(*ix)
        except Exception:
            return None
    with ThreadPoolExecutor(6) as ex:
        R = [r for r in ex.map(f, L) if r]
    now = int(time.time())
    for r in sorted(R, key=lambda r: min(r["sap"])):
        for pz, sec, xo, adil, sap, ayr, vk, det in r["S"]:
            print(f"🚨 {r['mac'][:34]:<34} {r['dk']:>4}' {r['skor'][0]}-{r['skor'][1]} | {pz} {sec}: 1xBet {xo} · uzlaşı adil {adil:.2f}"
                  f" · kısma %{100 * sap:.1f} (diğerlerinden {100 * ayr:.0f} puan fazla) · {r['n']} büro{' +Volkano' if r['vk'] else ''}")
            if kaydet is not None:
                kaydet.execute("INSERT OR IGNORE INTO s (mid, pazar, sec, t, mac, lig, dk, g1, g2, xb, adil, sap, ayrik, n, vk, detay) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               (r["mid"], pz, sec, now, r["mac"], r["lig"], str(r["dk"]), r["skor"][0], r["skor"][1], xo, round(adil, 3),
                                round(sap, 4), round(ayr, 4), r["n"], vk, json.dumps(det)))
    if kaydet is not None:
        kaydet.commit()
        try:
            tmp = SON + ".tmp"
            json.dump({"t": now, "canli": len(L), "M": R}, open(tmp, "w"), ensure_ascii=False)
            os.replace(tmp, SON)
        except Exception:
            pass
    print(f"{datetime.now(TR):%H:%M:%S} · canlı {len(L)} · 1xBet+{MIN_BURO} büro olan {len(R)} · sinyal {sum(len(r['S']) for r in R)}", flush=True)
    return P


def sonuclandir(c, P):
    """7M programında bitmiş (durum 4) maçların son skoru"""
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


def rapor():
    c = db()
    R = c.execute("SELECT pazar, sec, xb, adil, sap, h, a, mac, g1, g2, dk FROM s").fetchall()
    B = [r for r in R if r[5] is not None]
    print(f"sinyal {len(R)} · biten {len(B)}")
    for ad, f in (("HEPSİ", lambda r: True), ("MS", lambda r: r[0] == "MS"), ("Alt/Üst", lambda r: r[0] == "AU"),
                  ("kısma %12+", lambda r: r[4] <= -0.12), ("MS favori yönü (1xBet oranı < 2.5)", lambda r: r[0] == "MS" and r[2] < 2.5)):
        X = [r for r in B if f(r)]
        if not X:
            continue
        w = sum(1 for r in X if kazandi(r[0], r[1], r[5], r[6]))
        net = sum((r[2] - 1) if kazandi(r[0], r[1], r[5], r[6]) else -1 for r in X)
        bek = sum(1 / r[3] for r in X)
        print(f"  {ad:<36} {len(X):>4} · tuttu {w} (%{round(100 * w / len(X))}, uzlaşı beklentisi %{round(100 * bek / len(X))}) · 1xBet oranıyla ROI {100 * net / len(X):+.1f}")
    for r in B[-15:]:
        print(f"    {r[7][:30]:<30} {r[10]}' {r[8]}-{r[9]} {r[0]} {r[1]} @{r[2]} -> {r[5]}-{r[6]} {'✓' if kazandi(r[0], r[1], r[5], r[6]) else '✗'}")


def sayfa():
    """SAHA 'Uzlaşı' sekmesi verisi: son tur (canlı maç kartları, sinyalliler önce) + bitenler (✓/✗) + karne"""
    out = {"M": [], "B": [], "karne": [], "yas": None, "canli": 0}
    try:
        d = json.load(open(SON))
        out["yas"] = int(time.time() - d.get("t", 0)); out["canli"] = d.get("canli", 0)
        M = d.get("M") or []
        for m in M:
            m["sinyal"] = [{"pazar": z[0], "sec": z[1], "xb": z[2], "adil": round(z[3], 2), "sap": round(100 * z[4], 1)} for z in m.get("S") or []]
            m["sig_ms"] = next((z["sec"] for z in m["sinyal"] if z["pazar"] == "MS"), None)
            m["sig_au"] = next((z["sec"] for z in m["sinyal"] if z["pazar"] == "AU"), None)
        M.sort(key=lambda m: (not m["sinyal"], -m.get("ayrik", 0)))
        out["M"] = M
    except Exception:
        pass
    if os.path.exists(DB):
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        try:
            R = c.execute("SELECT pazar, sec, xb, adil, sap, h, a, mac, g1, g2, dk, t, lig, n FROM s ORDER BY t DESC").fetchall()
        finally:
            c.close()
        B = [r for r in R if r[5] is not None]
        for r in B[:150]:
            out["B"].append({"pazar": r[0], "sec": r[1], "xb": r[2], "adil": r[3], "sap": round(100 * r[4], 1), "son": f"{r[5]}-{r[6]}",
                             "mac": r[7], "an": f"{r[8]}-{r[9]}", "dk": r[10], "saat": datetime.fromtimestamp(r[11], TR).strftime("%d.%m %H:%M"),
                             "lig": r[12], "n": r[13], "ok": kazandi(r[0], r[1], r[5], r[6])})
        for ad, f in (("Hepsi", lambda r: True), ("Maç sonucu", lambda r: r[0] == "MS"), ("Alt / Üst", lambda r: r[0] == "AU"),
                      ("Kısma %12+", lambda r: r[4] <= -0.12)):
            X = [r for r in B if f(r)]
            if not X:
                continue
            w = sum(1 for r in X if kazandi(r[0], r[1], r[5], r[6]))
            net = sum((r[2] - 1) if kazandi(r[0], r[1], r[5], r[6]) else -1 for r in X)
            out["karne"].append({"ad": ad, "n": len(X), "w": w, "yuz": round(100 * w / len(X)), "bek": round(100 * sum(1 / r[3] for r in X) / len(X)),
                                 "net": round(net, 2), "roi": round(100 * net / len(X), 1)})
        out["bekleyen"] = len(R) - len(B)
        # 07.12 kullanıcı: sinyaller oran değişince kaybolmasın — sonuç bekleyen bütün kayıtlı sinyaller (son 6 saat)
        simdi = {m.get("mid"): m for m in out["M"]}
        for r in R:
            if r[5] is not None or r[11] < time.time() - 6 * 3600:
                continue
            mid = None
            out.setdefault("A", []).append({"pazar": r[0], "sec": r[1], "xb": r[2], "adil": r[3], "sap": round(100 * r[4], 1), "mac": r[7],
                                             "an": f"{r[8]}-{r[9]}", "dk": r[10], "saat": datetime.fromtimestamp(r[11], TR).strftime("%H:%M"), "lig": r[12], "n": r[13], "t": r[11]})
        # 07.12 kullanıcı "çok karışık": maç başına TEK kart; her sinyal "ne oyna" diye açık satır
        ad2m = {m["mac"]: m for m in out["M"]}
        G = {}
        for a_ in out.get("A") or []:
            if not a_["mac"] or not a_["mac"].replace("-", "").strip():
                continue
            if a_["sap"] > -12:                              # 09.12 kullanıcı: sadece kârlı grup — 1xBet %12+ kısmış (karne %42 / beklenen %33, ROI +17)
                continue
            dk_ = re.match(r"\s*(\d+)", str(a_["dk"] or ""))
            if dk_ and int(dk_.group(1)) < 16:               # 09.12: ilk 15 dk'daki %12+ sinyaller zararda (65 sinyal, ROI -8; MS 2 -27) — 16'+ ROI ~+28
                continue
            g = G.setdefault(a_["mac"], {"mac": a_["mac"], "lig": a_["lig"], "S": [], "simdi": None})
            if a_["pazar"] == "MS":
                ne = {"1": "Ev sahibi kazanır (1)", "X": "Beraberlik (X)", "2": "Deplasman kazanır (2)"}.get(a_["sec"], a_["sec"])
            else:
                L, yon = a_["sec"].split()
                n = int(float(L) + 0.5)
                ne = f"{L} {yon} ({n}+ gol)" if yon == "Üst" else f"{L} {yon} (en çok {n - 1} gol)"
            key = (a_["pazar"], a_["sec"])
            if any((x["pazar"], x["sec"]) == key for x in g["S"]):          # aynı bahis tekrar (yeni skor) -> ilki yeter
                continue
            g["S"].append(dict(a_, ne=ne))
            m = ad2m.get(a_["mac"])
            if m:
                g["simdi"] = {"dk": m["dk"], "skor": f"{m['skor'][0]}-{m['skor'][1]}", "xb": m["xb"], "au": m.get("au")}
        for g in G.values():
            for x in g["S"]:
                x["simdi_oran"] = None
                if g["simdi"]:
                    if x["pazar"] == "MS" and x["sec"] in "1X2":
                        x["simdi_oran"] = g["simdi"]["xb"]["1X2".index(x["sec"])]
                    elif g["simdi"]["au"] and x["sec"].split()[0] == f"{g['simdi']['au']['cz']:g}":
                        x["simdi_oran"] = g["simdi"]["au"]["xu" if x["sec"].endswith("Üst") else "xa"]
        out["G"] = sorted(G.values(), key=lambda g: -max(x["t"] for x in g["S"]))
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
