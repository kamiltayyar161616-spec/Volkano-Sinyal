"""09.12 — ARB TERS testi (sadece okur, hiçbir şeyi değiştirmez).
Para çok aşırı yığılan taraf kaybediyor mu? Tersini oynasaydık ne olurdu?
  Alt/Üst : yığılma Üst'teyse Alt (tersi tek seçim) — Betfair BACK, %5 komisyon
  1X2     : yığılan seçeneğe LAY (Betfair'de 'olmaz' oynamak) — ROI risk edilen paraya göre
Kaynaklar: sinyal tablosu (sinyal anı) + kapanış (maç başlamadan önceki son okuma, snap 3 gün tutulur)
Kullanım: python3 arb_ters.py
"""
import json
import sqlite3

import arb_para as A

KOM = A.KOM


def ters_au(oran_ters, kazandi_sinyal):
    """sinyal kaybettiyse (kazandi_sinyal False) ters kazanır"""
    return (oran_ters - 1) * (1 - KOM) if kazandi_sinyal is False else -1.0


def lay(oran, kazandi_sinyal):
    """1 € lay kazancı (1-KOM), kaybederse (oran-1). ROI risk edilen (oran-1) üzerinden hesaplanır"""
    return ((1 - KOM) if kazandi_sinyal is False else -(oran - 1)), (oran - 1)


def ozet(ad, X):
    """X: [(net, risk, ters_tuttu)]"""
    if not X:
        return
    n = len(X)
    w = sum(1 for x in X if x[2])
    net = sum(x[0] for x in X)
    risk = sum(x[1] for x in X)
    roi = 100 * net / risk if risk else 0
    yari = n // 2
    r1 = 100 * sum(x[0] for x in X[:yari]) / (sum(x[1] for x in X[:yari]) or 1) if yari else 0
    r2 = 100 * sum(x[0] for x in X[yari:]) / (sum(x[1] for x in X[yari:]) or 1)
    isaret = "✅" if roi >= 35 and r1 > 0 and r2 > 0 else ("🟡" if roi > 0 else "❌")
    print(f"  {isaret} {ad:<34} n {n:>4} · ters tuttu %{round(100 * w / n):>3} · ROI {roi:+6.1f}%  (eski yarı {r1:+.0f} / yeni yarı {r2:+.0f})")


def main():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    R = c.execute("SELECT pazar, sec, oran, ihtimal, pay, hacim, canli, h, a, t FROM sinyal WHERE h IS NOT NULL ORDER BY t").fetchall()
    print(f"\n=== 1) SİNYAL ANI · {len(R)} sonuçlanmış sinyal ===")
    print("   (Alt/Üst ters oranı = 1/(1-ihtimal) × 0.98 tahmini; 1X2 = LAY)")
    for esik in (0.25, 0.30, 0.35, 0.40, 0.50):
        for pzad, pf in (("Alt/Üst", lambda p: p != "1x2"), ("1X2 lay", lambda p: p == "1x2")):
            for zad, zf in (("maç öncesi", lambda r: not r[6]), ("canlı", lambda r: r[6]), ("hepsi", lambda r: True)):
                X = []
                for r in R:
                    if not pf(r[0]) or not zf(r) or r[4] - r[3] < esik:
                        continue
                    k = A.kazandi(r[0], r[1], r[7], r[8])
                    if k is None:
                        continue
                    if r[0] == "1x2":
                        net, risk = lay(r[2], k)
                    else:
                        ot = 0.98 / max(1 - r[3], 0.02)
                        net, risk = ters_au(ot, k), 1.0
                    X.append((net, risk, k is False))
                ozet(f"fark {int(esik * 100)}+ · {pzad} · {zad}", X)
        print()

    K = c.execute("""SELECT s.pazar, s.oran, s.para, o.h, o.a, s.t FROM sonuc o JOIN snap s ON s.mid = o.mid
                     WHERE s.t = (SELECT MAX(t) FROM snap x WHERE x.mid = o.mid AND x.t <= CAST(strftime('%s', s.ko) AS INTEGER) + 120)
                     ORDER BY s.t""").fetchall()
    c.close()
    print(f"=== 2) KAPANIŞ · {len(K)} pazar (snap son 3 gün) · gerçek ters oranıyla ===")
    for esik in (0.25, 0.30, 0.35, 0.40, 0.50):
        for pzad, pf in (("Alt/Üst", lambda p: p != "1x2"), ("1X2 lay", lambda p: p == "1x2")):
            for had, hf in (("hepsi", lambda t: True), ("10.000€+", lambda t: t >= 10000)):
                X = []
                for pz, oj, pj, h, a, t in K:
                    if not pf(pz):
                        continue
                    O, V = json.loads(oj), json.loads(pj)
                    top, RR = A.analiz({"oran": O, "para": V})
                    if top < A.MIN_HACIM or not hf(top):
                        continue
                    for z in RR:
                        if z["fark"] < esik:
                            continue
                        k = A.kazandi(pz, z["sec"], h, a)
                        if k is None:
                            continue
                        if pz == "1x2":
                            net, risk = lay(z["oran"], k)
                        else:
                            diger = [y for y in RR if y["sec"] != z["sec"]]
                            if not diger or not diger[0].get("oran"):
                                continue
                            net, risk = ters_au(diger[0]["oran"], k), 1.0
                        X.append((net, risk, k is False))
                ozet(f"fark {int(esik * 100)}+ · {pzad} · {had}", X)
        print()
    print("✅ = ROI %35+ ve iki yarıda da kârlı · 🟡 = kârlı ama yetersiz/kararsız · ❌ = zarar")


if __name__ == "__main__":
    main()
