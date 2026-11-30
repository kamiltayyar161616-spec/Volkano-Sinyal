"""Değersiz Alt/Üst sinyalleri — değer bandı (0.05 adım) × yön (Üst / Alt / toplam), düz ve TERS.
Salt okuma: botun DB'sini okur (önce sonuçlanmamışları ozet ile kapatır).
Maç + skor + yön başına tek sinyal: o skorda görülen en ucuz (en düşük değer) satır.
Ters = aynı çizginin karşı tarafı. Karşı oranın gerçeği iz tablosunda yok; tahmin iddaa'nın A/Ü marjından:
  ters ≈ 1 / (M − 1/oran), M = ucuz_liste.json'daki canlı çizgilerin medyan (1/Ü + 1/A) değeri (yoksa 1.12).
Ayrıca başabaş oran (1 / ters tutma oranı) verilir: gerçek ters oran bunun üstündeyse ters kârlı.
Kullanım: python3 ucuz_deger.py"""
import json, os, statistics
from collections import defaultdict
import ucuz_bot as U

BANT = [(0, .10)] + [(round(.10 + .05 * i, 2), round(.15 + .05 * i, 2)) for i in range(8)]


def marj():
    try:
        L = json.load(open(U.LISTE))
        L = L.get("liste", L) if isinstance(L, dict) else L
        M = [1 / z["ust"] + 1 / z["alt"] for s in (L.values() if isinstance(L, dict) else L)
             for z in s.get("cizgiler", []) if z.get("ust") and z.get("alt")]
        if len(M) >= 10:
            return statistics.median(M), len(M)
    except Exception:
        pass
    return 1.12, 0


def main():
    c = U.db()
    try:
        U.ozet(c)
    except Exception as ex:
        print("sonuçlandırma hatası:", ex)
    M, nM = marj()
    TEK = {}
    for t, iid, mac, dk, g1, g2, sinyal, cz, oran, adil, r, h, a, tor in c.execute(
            "SELECT t, iid, mac, dk, g1, g2, sinyal, cz, oran, adil, r, h, a, ters_oran FROM iz WHERE h IS NOT NULL AND r IS NOT NULL ORDER BY t"):
        yon = sinyal.split()[0]
        k = (iid, g1, g2, yon)
        if k not in TEK or r < TEK[k]["r"]:
            top = h + a
            w = top > cz if yon == "Üst" else top < cz
            ters_o = tor or (1 / (M - 1 / oran) if M - 1 / oran > 0.02 else None)
            TEK[k] = dict(t=t, dk=dk, yon=yon, o=oran, r=r, w=w, to=ters_o, gercek=bool(tor))
    S = list(TEK.values())
    if not S:
        return print("sonuçlanmış sinyal yok")
    print(f"SİNYAL (maç+skor+yön başına en ucuz): {len(S)} · Üst {sum(e['yon'] == 'Üst' for e in S)} · Alt {sum(e['yon'] == 'Alt' for e in S)}")
    print(f"gerçek ters oranı kayıtlı sinyal: {sum(e['gercek'] for e in S)} (kalanı tahmin)")
    print(f"iddaa A/Ü marjı M = {M:.3f}" + (f" ({nM} canlı çizgiden)" if nM else " (varsayılan)") + " · ters oran tahmini = 1/(M − 1/oran)")

    def satir(L):
        n = len(L)
        if not n:
            return "   -"
        w = sum(e["w"] for e in L)
        roi = sum((e["o"] - 1) if e["w"] else -1 for e in L) / n
        T = [e for e in L if e["to"] and e["to"] > 1]
        tw = n - w
        troi = sum((e["to"] - 1) if not e["w"] else -1 for e in T) / len(T) if T else 0
        bas = f"{n / tw:5.2f}" if tw else "  ∞  "
        to = statistics.median(e["to"] for e in T) if T else 0
        return (f"n{n:4d} | DÜZ {w:3d} tuttu %{100 * w / n:3.0f} ort oran {sum(e['o'] for e in L) / n:5.2f} ROI {100 * roi:+6.1f}%"
                f" | TERS {tw:3d} tuttu %{100 * tw / n:3.0f} başabaş {bas} tahmini oran ~{to:4.2f} ROI {100 * troi:+6.1f}%")

    for baslik, f in (("ÜST", lambda e: e["yon"] == "Üst"), ("ALT", lambda e: e["yon"] == "Alt"), ("ÜST + ALT BERABER", lambda e: True)):
        print(f"\n== {baslik}")
        for lo, hi in BANT:
            L = [e for e in S if f(e) and lo <= e["r"] < hi]
            if L:
                print(f"  değer {lo:.2f}-{hi:.2f}  {satir(L)}")
        print(f"  {'TOPLAM':15s}  {satir([e for e in S if f(e)])}")

    print("\n== DEĞER BANDI × DAKİKA (n≥4)")
    dkb = lambda d: "0-30'" if d < 30 else "30-60'" if d < 60 else "60-70'" if d < 70 else "70'+"
    for yon in ("Üst", "Alt"):
        for lo, hi in BANT:
            G = defaultdict(list)
            for e in S:
                if e["yon"] == yon and lo <= e["r"] < hi:
                    G[dkb(e["dk"])].append(e)
            for d in ("0-30'", "30-60'", "60-70'", "70'+"):
                if len(G[d]) >= 4:
                    print(f"  {yon} {lo:.2f}-{hi:.2f} {d:7s} {satir(G[d])}")


if __name__ == "__main__":
    main()
