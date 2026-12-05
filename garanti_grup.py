"""3+ Üst: 'garanti' gruplar — tutma oranı + sinyal anındaki iddaa oranıyla oynansaydı kâr/zarar (SADECE OKUR).
Oynanan: skor+1.5 Üst (+2 gol) ve skor+2.5 Üst (+3 gol), sinyal anındaki iddaa oranı, 1 birim."""
import ucuz_bot as U
from ucuz_deger3 import kumeler

K = kumeler(U.db())


def dusus_var(k): return any(d is not None and d >= .05 for L, o, r, d in k["cizgi"])


def riskli(k): return k["dk"] < 50 and not dusus_var(k) and .15 <= k["dmin"] < .20


def oran(k, fark): return next((o for L, o, r, d in k["cizgi"] if abs(L - k["g"] - fark) < 1e-9), None)


def grup(ad, Y):
    n = len(Y)
    if not n:
        return
    s = f"{ad:<34} n={n:>2} · +1 %{round(100 * sum(k['ek'] >= 1 for k in Y) / n):>3} · +2 %{round(100 * sum(k['ek'] >= 2 for k in Y) / n):>3} · +3 %{round(100 * sum(k['ek'] >= 3 for k in Y) / n):>3}"
    for fark, gerek, ad2 in ((1.5, 2, "skor+1.5"), (2.5, 3, "skor+2.5")):
        B = [(oran(k, fark), k["ek"] >= gerek) for k in Y if oran(k, fark)]
        if B:
            kar = sum((o - 1) if w else -1 for o, w in B)
            ort = sum(o for o, w in B) / len(B)
            bb = len(B) / max(1, sum(w for o, w in B))
            s += f"\n      {ad2} Üst: {len(B):>2} oyun · tuttu {sum(w for o, w in B)} · ort oran {ort:.2f} · başabaş {bb:.2f} · kâr {kar:+.2f} birim · ROI %{round(100 * kar / len(B)):+d}"
    print(s)


print(f"Toplam {len(K)} küme\n")
grup("HEPSİ", K)
grup("Riskli HARİÇ", [k for k in K if not riskli(k)])
grup("Düşüş VAR", [k for k in K if dusus_var(k)])
grup("Sinyal ≥50'", [k for k in K if k["dk"] >= 50])
grup("En düşük değer ≥0.25", [k for k in K if k["dmin"] >= .25])
grup("Düşüş VAR veya ≥0.25", [k for k in K if dusus_var(k) or k["dmin"] >= .25])
grup("≥50' veya düşüş VAR veya ≥0.25", [k for k in K if k["dk"] >= 50 or dusus_var(k) or k["dmin"] >= .25])
grup("Riskli (karşılaştırma)", [k for k in K if riskli(k)])
