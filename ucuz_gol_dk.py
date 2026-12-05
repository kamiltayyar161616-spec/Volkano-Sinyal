"""Ucuz A/Ü 3+ Üst sinyali: sinyalden sonra gollerin DAKİKASI (7M gol listesi) — hemen oynamak yerine ne kadar beklenebilir? (SADECE OKUR)
python3 ucuz_gol_dk.py [liste]"""
import re, sys, time
from collections import defaultdict

import ucuz_bot as U
import m7_arsiv as A
from ucuz_3lu import kumeler


def dkf(x):
    """'45+2' -> 45.2 · '90+4' -> 90.4 · '67' -> 67"""
    m = re.match(r"(\d+)(?:\+(\d+))?", str(x))
    return int(m.group(1)) + (int(m.group(2)) / 10 if m.group(2) else 0) if m else None


def main():
    c = U.db()
    K = kumeler(c)
    MID = {}
    for mac, mid in c.execute("SELECT mac, MAX(mid) FROM iz WHERE mid IS NOT NULL GROUP BY mac"):
        MID[mac] = mid
    S = []
    for k in K:
        mid = MID.get(k["mac"])
        if not mid:
            continue
        st, b = A.get(f"https://data.7mdt.com/goaldata/en/{mid}.js")
        time.sleep(0.3)
        gl = A.goller_oku(b) if st == 200 and b else None
        if gl is None:
            continue
        G = []                                         # sinyalden SONRAki gollerin dakikası
        for d, s in gl:
            if not re.match(r"^\d+-\d+$", str(s)):
                continue
            h, a = map(int, s.split("-"))
            if h + a > k["g"]:
                G.append(dkf(d))
        G = [g for g in G if g is not None]
        if len(G) != k["ek"]:                          # 7M gol listesi sonuçla tutmuyorsa atla
            continue
        S.append(dict(k, G=G, bek=[round(g - k["dk"]) for g in G]))
    n = len(S)
    print(f"=== UCUZ A/Ü 3+ ÜST SİNYALİ · gol dakikası bulunan {n} maç (toplam {len(K)})\n")
    for i, ad in ((0, "+1. gol"), (1, "+2. gol"), (2, "+3. gol")):
        B = sorted(s["bek"][i] for s in S if len(s["bek"]) > i)
        if B:
            q = lambda p: B[min(len(B) - 1, int(p * len(B)))]
            print(f"{ad}: {len(B)} maçta geldi · sinyalden sonra bekleme: en hızlı {B[0]} dk · yarısı ≤{q(0.5)} dk · %75'i ≤{q(0.75)} dk · en geç {B[-1]} dk")
    print("\n--- BEKLERSEN: sinyalden sonra X dk gol olmadıysa, ondan sonra ne oluyor?")
    print("  bekle   gol olmadan geçen maç   sonra +1 gol   sonra +2 gol   sonra +3 gol")
    for W in (0, 3, 5, 8, 10, 15, 20, 25, 30):
        Y = [s for s in S if not s["bek"] or s["bek"][0] > W]
        if len(Y) < 5:
            continue
        p = lambda m: 100 * sum(1 for s in Y if len([x for x in s["bek"] if x > W]) >= m) / len(Y)
        print(f"  {W:3} dk   {len(Y):4} maç ({100 * len(Y) / n:3.0f}%)           %{p(1):3.0f}            %{p(2):3.0f}            %{p(3):3.0f}"
              f"   → başa baş oran +1 {100 / p(1) if p(1) else 0:4.2f} · +2 {100 / p(2) if p(2) else 0:4.2f} · +3 {100 / p(3) if p(3) else 0:4.2f}")
    print("\n--- sinyal dakikasına göre ilk golün (+1) gelme süresi")
    for a, b in ((0, 31), (31, 61), (61, 200)):
        B = sorted(s["bek"][0] for s in S if a <= s["dk"] < b and s["bek"])
        Z = [s for s in S if a <= s["dk"] < b]
        if Z:
            print(f"  sinyal {a}–{b - 1}. dk: {len(Z)} maç · +1 gol gelen {len(B)} · ortanca bekleme {B[len(B) // 2] if B else '-'} dk · "
                  f"10 dk içinde %{100 * sum(1 for x in B if x <= 10) / len(Z):.0f} · 20 dk içinde %{100 * sum(1 for x in B if x <= 20) / len(Z):.0f}")
    print("\n--- DEĞER BANDINA GÖRE (sinyal anı) · gol dakikası ve isabet")
    def bant(ad, Y):
        if len(Y) < 3:
            return
        m = len(Y)
        b1 = sorted(s["bek"][0] for s in Y if s["bek"])
        p = lambda k: 100 * sum(1 for s in Y if len(s["bek"]) >= k) / m
        print(f"  {ad:26} {m:3} maç · +1 %{p(1):3.0f} +2 %{p(2):3.0f} +3 %{p(3):3.0f} · ilk gol ortanca {b1[len(b1) // 2] if b1 else '-'} dk"
              f" (10 dk içinde %{100 * sum(1 for x in b1 if x <= 10) / m:.0f}) · başa baş +1 {100 / p(1) if p(1) else 0:.2f} +2 {100 / p(2) if p(2) else 0:.2f}")
    for a_, b_, ad in ((0, 0.25, "değer <0.25 (çok ucuz)"), (0.25, 0.35, "değer 0.25–0.35"), (0.35, 0.45, "değer 0.35–0.45"), (0.45, 9, "değer 0.45+")):
        bant(ad, [s for s in S if s["deger"] is not None and a_ <= s["deger"] < b_])
    for a_, b_, ad in ((1, 2, "en alt Üst oranı <2"), (2, 3, "en alt Üst oranı 2–3"), (3, 5, "en alt Üst oranı 3–5"), (5, 999, "en alt Üst oranı 5+")):
        bant(ad, [s for s in S if s["od"] and a_ <= s["od"] < b_])
    for a_, b_, ad in ((-9, 0.05, "iddaa düşüşü <%5"), (0.05, 0.15, "iddaa düşüşü %5–15"), (0.15, 9, "iddaa düşüşü %15+")):
        bant(ad, [s for s in S if s["dus"] is not None and a_ <= s["dus"] < b_])
    if "liste" in sys.argv[1:]:
        print("\n=== MAÇLAR")
        for s in sorted(S, key=lambda s: s["t"]):
            print(f"  {s['mac'][:32]:32} sinyal {s['dk']:3.0f}' {s['skor']} → son {s['son']} · sonraki goller: {s['G']} · bekleme {s['bek']} dk")


if __name__ == "__main__":
    main()
