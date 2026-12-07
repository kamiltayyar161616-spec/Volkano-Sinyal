"""07.12 kullanıcı: Betfair Exchange maç öncesi KAPANIŞ oranları (NowGoal/goaloo 1x2 dosyası, SD Oran'ın ng_late kaydı) — biten maçlarla.
Sorular: Betfair gerçekten en yüksek oranı mı veriyor? Pinnacle'a göre ne kadar yüksek? Betfair oranıyla (komisyon düşülünce) oynasak ne olurdu?
Sadece okur.   python3 betfair_analiz.py [komisyon_yüzde=5]"""
import json
import sys
from collections import defaultdict

import nowgoal as ng

KOM = (float(sys.argv[1]) if len(sys.argv) > 1 else 5.0) / 100
BF = ("Betfair Exchange",)


def net(o):
    """borsa: kazançtan komisyon düşülür"""
    return 1 + (o - 1) * (1 - KOM)


def main():
    c = ng._conn()
    R = c.execute("""SELECT l.data_json, m.ft_h, m.ft_a FROM ng_late l JOIN ng_match m ON m.mid = l.mid
                     WHERE m.ft_h IS NOT NULL AND l.data_json IS NOT NULL""").fetchall()
    c.close()
    n = 0
    ust = defaultdict(int)             # en yüksek oranı kim verdi (seçenek bazında)
    oran_bp = []                       # Betfair / Pinnacle oran oranı
    marj_bf, marj_pin = [], []
    G = defaultdict(lambda: [0, 0, 0.0])          # grup -> [oyun, kazanan, net]
    for dj, h, a in R:
        try:
            d = json.loads(dj)
        except (TypeError, ValueError):
            continue
        B = d.get("books") or {}
        bf = next((B[k].get("c") for k in BF if B.get(k) and B[k].get("c")), None)
        pin = (B.get("Pinnacle") or {}).get("c")
        if not bf or not pin or not all(bf) or not all(pin):
            continue
        n += 1
        res = 0 if h > a else 1 if h == a else 2
        marj_bf.append(sum(1 / x for x in bf) - 1); marj_pin.append(sum(1 / x for x in pin) - 1)
        t = sum(1 / x for x in pin)
        adil = [x * t for x in pin]                                # Pinnacle marjsız
        for i in range(3):
            en = max(((k, v["c"][i]) for k, v in B.items() if v.get("c") and v["c"][i]), key=lambda z: z[1])
            ust[en[0]] += 1
            oran_bp.append(bf[i] / pin[i])
            kaz = res == i
            o = net(bf[i])
            fark = o / adil[i] - 1                                 # komisyon sonrası Betfair, Pinnacle adiline göre
            sec = "1X2"[i]
            for ad in (f"Hepsi", f"Seçenek {sec}",
                       "BF > Pin adil (kom. sonrası)" if fark > 0 else "BF ≤ Pin adil",
                       "BF fark %3+" if fark >= 0.03 else None,
                       "BF fark %5+" if fark >= 0.05 else None,
                       "Favori (Pin < 2.0)" if pin[i] < 2.0 else ("Orta (2.0–4.0)" if pin[i] < 4 else "Sürpriz (4.0+)")):
                if ad:
                    g = G[ad]; g[0] += 1; g[1] += kaz; g[2] += (o - 1) if kaz else -1
    if not n:
        print("Betfair + Pinnacle kapanışı olan biten maç yok"); return
    print(f"{n} biten maç · Betfair kapanış marjı ort %{100 * sum(marj_bf) / n:.2f} · Pinnacle %{100 * sum(marj_pin) / n:.2f} · komisyon %{100 * KOM:g}")
    oran_bp.sort()
    print(f"Betfair/Pinnacle oran oranı: ortanca {oran_bp[len(oran_bp) // 2]:.3f} · Betfair daha yüksek %{round(100 * sum(1 for x in oran_bp if x > 1.001) / len(oran_bp))}"
          f" · eşit %{round(100 * sum(1 for x in oran_bp if abs(x - 1) <= 0.001) / len(oran_bp))}")
    print("En yüksek oranı veren (izlenen bürolar arasında, seçenek sayısı):",
          ", ".join(f"{k} {v}" for k, v in sorted(ust.items(), key=lambda z: -z[1])[:8]))
    print(f"\nBetfair kapanış oranıyla 1 birim (komisyon %{100 * KOM:g} kazançtan düşülmüş):")
    for ad, (k, w, s) in sorted(G.items(), key=lambda z: -z[1][0]):
        print(f"  {ad:<30} oyun {k:>5}  kazanan %{round(100 * w / k):>3}  ROI {100 * s / k:+6.1f}")


if __name__ == "__main__":
    main()
