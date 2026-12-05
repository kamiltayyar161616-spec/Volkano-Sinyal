"""Gol olmayan 4 maçın deseni: sinyal erken (≤50'), iddaa son 2 dk'da düşüş YOK, skor+1.5 Üst değeri ≥0.45 — 73 maçta bu desene uyup gol gelen var mı? (SADECE OKUR)"""
import ucuz_bot as U
from ucuz_deger3 import kumeler

K = kumeler(U.db())


def d15(k):
    return next((r for L, o, r, d in k["cizgi"] if abs(L - k["g"] - 1.5) < 1e-9), None)


def dusus_yok(k):
    return all(d is None or d < 0.05 for L, o, r, d in k["cizgi"])


def goster(ad, Y):
    n = len(Y)
    if not n:
        print(f"\n== {ad}: 0 maç"); return
    g0 = sum(1 for k in Y if k["ek"] == 0)
    print(f"\n== {ad}: {n} maç · gol YOK {g0} (%{100 * g0 / n:.0f}) · +1 gol {n - g0} (%{100 * (n - g0) / n:.0f}) · +2 gol %{100 * sum(1 for k in Y if k['ek'] >= 2) / n:.0f}")
    for k in sorted(Y, key=lambda k: k["t"]):
        print(f"   {'✗' if k['ek'] == 0 else '✓'} {k['mac'][:34]:34} {k['dk']:3.0f}' {k['skor']} → {k['son']} (+{k['ek']}) · skor+1.5 değer {d15(k)} · "
              + " ".join(f"Ü{L:g}@{o}({r})" for L, o, r, d in k["cizgi"]))


goster("TAM DESEN (≤50' + düşüş yok + skor+1.5 değer ≥0.45)", [k for k in K if k["dk"] <= 50 and dusus_yok(k) and (d15(k) or 0) >= 0.45])
goster("düşüş yok + skor+1.5 değer ≥0.45 (dakika serbest)", [k for k in K if dusus_yok(k) and (d15(k) or 0) >= 0.45])
goster("sadece düşüş yok", [k for k in K if dusus_yok(k)])
goster("düşüş VAR (karşılaştırma)", [k for k in K if not dusus_yok(k)])
