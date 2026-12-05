"""PİN ANİ maç öncesi — düşüş yüzdesine göre biten seçenekler (SADECE OKUR).
python3 pin_rapor.py [tur=onu]
Bant başına: seçenek, tuttu, Pinnacle oranının ima ettiği isabet, Pinnacle oranıyla ROI,
iddaa'da açık olan / iddaa oranıyla ROI / iddaa Pinnacle'ın yeni oranından % kaç yüksek ("iddaa geride" = pozitif),
kapanışa kadar düşüş devam etti %."""
import os, sqlite3, sys

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "pin_ani.db")
tur = sys.argv[1] if len(sys.argv) > 1 else "onu"
c = sqlite3.connect(DB)
R = c.execute("""SELECT d.dus, d.oran, d.ret, d.kaz, d.idd, d.idd_durum, d.kapanis, d.pazar, k.oran, k.kaz, k.durum
                 FROM dusen d JOIN sinyal s ON s.id=d.sid LEFT JOIN kupon k ON k.rid=d.rowid
                 WHERE s.tur=? AND s.h IS NOT NULL""", (tur,)).fetchall()
BANT = ((0.05, 0.10, "%5–10"), (0.10, 0.15, "%10–15"), (0.15, 0.20, "%15–20"), (0.20, 9, "%20+"), (0.15, 9, "%15+ toplam"))


def satir(ad, X):
    P = [x for x in X if x[2] is not None and abs(x[2] - 1) > 1e-9]           # Pinnacle (iade hariç)
    if not P:
        return
    n = len(P); w = sum(1 for x in P if x[2] > 1)
    ima = 100 * sum(1 / x[1] for x in P) / n
    roi = 100 * sum(x[2] - 1 for x in P) / n
    I = [x for x in X if x[10] == "oynandı" and x[8] and x[9] is not None]  # iddaa kuponu (kendi çizgisiyle sonuçlanmış)
    ist = ""
    if I:
        ni = len(I); wi = sum(x[9] for x in I)
        iroi = 100 * sum((x[8] - 1) if x[9] else -1 for x in I) / ni
        A = [x for x in X if x[4] and x[5] == "açık"]
        fark = 100 * (sum(x[4] / x[1] for x in A) / len(A) - 1) if A else 0
        geride = 100 * sum(1 for x in A if x[4] > x[1]) / len(A) if A else 0
        ist = f" | iddaa: {ni:3} kupon tuttu {wi:3} (%{100 * wi / ni:3.0f}) ROI {iroi:+5.0f}% · iddaa/Pin {fark:+5.1f}% · iddaa yüksek %{geride:3.0f}"
    K = [x for x in X if x[6]]
    kap = f" | kapanış devam %{100 * sum(1 for x in K if x[6] < x[1] * 0.995) / len(K):3.0f} ({len(K)})" if K else ""
    print(f"{ad:12} {n:4} seçenek tuttu {w:4} (%{100 * w / n:3.0f}, ima %{ima:3.0f}) Pin ROI {roi:+5.0f}%{ist}{kap}")


print(f"== PİN ANİ {tur} · biten seçenek {len(R)}")
satir("HEPSİ", R)
for a, b, ad in BANT:
    satir(ad, [x for x in R if a <= (x[0] or 0) < b])
print("\n-- %15+ pazar bazında")
PZ = {}
for x in R:
    if (x[0] or 0) >= 0.15:
        PZ.setdefault(x[7], []).append(x)
for k, v in sorted(PZ.items(), key=lambda z: -len(z[1])):
    satir(k[:12], v)
