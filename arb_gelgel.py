"""09.12 — "GEL GEL" testi (sadece okur): küçük para bir tarafa yığılınca TERSİNİ oynasaydık?
Yığılan taraftaki para = pazar toplamı × para payı. Fark = para payı − Betfair ihtimali.
Tersi:  Alt/Üst -> karşı taraf (gerçek Betfair oranı)
        1X2     -> ÇİFTE ŞANS (yığılan taraf kaybeder): adil oran 1/(1−p) — 1xBet/Volkano'da oynanabilir
Oran varsayımı: Betfair'den %5 eksik (komisyon / büro marjı). İki kaynak:
  1) KAPANIŞ  — maç başlamadan önceki son okuma (snap, 3 gün)
  2) SİNYAL   — sinyal anı (kalıcı kayıt; ters oranı ihtimalden)
  python3 arb_gelgel.py"""
import json
import sqlite3

import arb_para as A

PAY = 0.95


def ozet(ad, X):
    if not X:
        return
    n = len(X)
    w = sum(1 for x in X if x[0])
    net = sum((x[1] * PAY - 1) if x[0] else -1 for x in X)
    roi = 100 * net / n
    y = n // 2
    r1 = 100 * sum((x[1] * PAY - 1) if x[0] else -1 for x in X[:y]) / y if y else 0
    r2 = 100 * sum((x[1] * PAY - 1) if x[0] else -1 for x in X[y:]) / (n - y)
    ort = sum(x[1] for x in X) / n
    isaret = "✅" if roi >= 35 and r1 > 0 and r2 > 0 and n >= 15 else "🟡" if roi > 0 else "❌"
    print(f"  {isaret} {ad:<44} n {n:>4} · ters tuttu %{round(100 * w / n):>3} · ort. oran {ort:4.2f} · ROI {roi:+6.1f}%"
          f"  (eski {r1:+.0f} / yeni {r2:+.0f})")


def kapanis():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    K = c.execute("""SELECT s.pazar, s.oran, s.para, o.h, o.a, s.t FROM sonuc o JOIN snap s ON s.mid = o.mid
                     WHERE s.t = (SELECT MAX(t) FROM snap x WHERE x.mid = o.mid AND x.t <= CAST(strftime('%s', s.ko) AS INTEGER) + 120)
                     ORDER BY s.t""").fetchall()
    c.close()
    L = []
    for pz, oj, pj, h, a, t in K:
        top, RR = A.analiz({"oran": json.loads(oj), "para": json.loads(pj)})
        if top < A.MIN_HACIM:
            continue
        z = max(RR, key=lambda z: z["fark"])
        k = A.kazandi(pz, z["sec"], h, a)
        if k is None:
            continue
        if pz == "1x2":
            ot = 1 / max(1 - z["ihtimal"], 0.02)
        else:
            d = [y for y in RR if y["sec"] != z["sec"]]
            if not d:
                continue
            ot = d[0]["oran"]
        L.append({"pz": pz, "fark": z["fark"], "para": top * z["pay"], "oran": z["oran"], "ok": not k, "ot": ot})
    return L


def sinyal():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    R = c.execute("SELECT pazar, sec, oran, ihtimal, pay, hacim, canli, h, a FROM sinyal WHERE h IS NOT NULL ORDER BY t").fetchall()
    c.close()
    L = []
    for pz, sec, o, ih, pay, hac, canli, h, a in R:
        if canli:
            continue
        k = A.kazandi(pz, sec, h, a)
        if k is None:
            continue
        L.append({"pz": pz, "fark": pay - ih, "para": hac * pay, "oran": o, "ok": not k, "ot": 1 / max(1 - ih, 0.02)})
    return L


def rapor(ad, L):
    print(f"\n=== {ad} · {len(L)} yığılma (fark 25+ olanlar aşağıda) ===")
    L = [x for x in L if x["fark"] >= 0.25]
    for pzad, pf in (("1X2 → çifte şans", lambda p: p == "1x2"), ("Alt/Üst → karşı taraf", lambda p: p != "1x2"), ("hepsi", lambda p: True)):
        for pad, ff in (("para < 2.000 €", lambda v: v < 2000), ("para < 5.000 €", lambda v: v < 5000),
                        ("para < 10.000 €", lambda v: v < 10000), ("para 10.000 €+", lambda v: v >= 10000)):
            ozet(f"{pzad} · {pad}", [(x["ok"], x["ot"]) for x in L if pf(x["pz"]) and ff(x["para"])])
        ozet(f"{pzad} · < 10.000 € · yığılan oran 2+ (sürpriz tarafı)",
             [(x["ok"], x["ot"]) for x in L if pf(x["pz"]) and x["para"] < 10000 and x["oran"] >= 2])
        ozet(f"{pzad} · < 10.000 € · fark 40+",
             [(x["ok"], x["ot"]) for x in L if pf(x["pz"]) and x["para"] < 10000 and x["fark"] >= 0.40])
        print()


if __name__ == "__main__":
    rapor("1) KAPANIŞ (maç başı, son 3 gün)", kapanis())
    rapor("2) SİNYAL ANI (maç öncesi, bütün kayıt)", sinyal())
    print("Tersi oranı = Betfair × 0.95 · ✅ = ROI %35+, iki yarıda da kârlı, 15+ maç · 🟡 kârlı ama yetersiz · ❌ zarar")
