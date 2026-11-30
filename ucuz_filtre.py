"""Hazır filtreleri bizim veride sına (salt okuma). Maç+skor+yön başına tek sinyal (en ucuz) VE ayrıca ham (her satır).
Kullanım: python3 ucuz_filtre.py"""
import ucuz_bot as U

F = [("dk≤30 + Üst + r≤0.30 + oran 1.80–3.00", lambda e: e["dk"] <= 30 and e["y"] == "Üst" and e["r"] <= 0.30 and 1.80 <= e["o"] <= 3.00),
     ("dk≤30 + Üst + r≤0.25", lambda e: e["dk"] <= 30 and e["y"] == "Üst" and e["r"] <= 0.25),
     ("dk≤30 + Üst + r≤0.30 + oran 2.50–5.00", lambda e: e["dk"] <= 30 and e["y"] == "Üst" and e["r"] <= 0.30 and 2.50 <= e["o"] <= 5.00),
     ("dk≤30 + Üst + r≤0.30", lambda e: e["dk"] <= 30 and e["y"] == "Üst" and e["r"] <= 0.30),
     ("dk≤30 + Üst (hepsi)", lambda e: e["dk"] <= 30 and e["y"] == "Üst")]


def main():
    c = U.db()
    try:
        U.ozet(c)
    except Exception as ex:
        print("sonuçlandırma hatası:", ex)
    HAM, TEK = [], {}
    for t, iid, mac, dk, g1, g2, sinyal, cz, oran, r, h, a in c.execute(
            "SELECT t, iid, mac, dk, g1, g2, sinyal, cz, oran, r, h, a FROM iz WHERE h IS NOT NULL AND r IS NOT NULL ORDER BY t"):
        y = sinyal.split()[0]
        e = dict(t=t, mac=mac, dk=dk, y=y, r=r, o=oran, cz=cz, skor=f"{g1}-{g2}", son=f"{h}-{a}",
                 w=(h + a > cz) if y == "Üst" else (h + a < cz))
        HAM.append(e)
        k = (iid, g1, g2, y)
        if k not in TEK or r < TEK[k]["r"]:
            TEK[k] = e
    for ad, S in (("TEK (maç+skor+yön başına en ucuz)", list(TEK.values())), ("HAM (her sinyal satırı)", HAM)):
        print(f"\n== {ad}: {len(S)} sinyal")
        for fa, f in F:
            L = [e for e in S if f(e)]
            if not L:
                print(f"  {fa:40s} n 0"); continue
            w = sum(e["w"] for e in L); net = sum((e["o"] - 1) if e["w"] else -1 for e in L)
            print(f"  {fa:40s} n{len(L):3d}  {w}-{len(L) - w}  %{100 * w / len(L):3.0f}  net {net:+6.2f}u  ROI {100 * net / len(L):+6.1f}%")
    print("\n== TEK · dk≤30 + Üst + r≤0.30 sinyalleri")
    for e in sorted((e for e in TEK.values() if e["dk"] <= 30 and e["y"] == "Üst" and e["r"] <= 0.30), key=lambda e: e["t"]):
        print(f"  {U.datetime.fromtimestamp(e['t'], U.TR):%d.%m %H:%M} {e['mac'][:34]:34s} {e['dk']:3.0f}' {e['skor']} Üst {e['cz']:g} @{e['o']} r{e['r']:.2f} -> {e['son']} {'✓' if e['w'] else '✗'}")


if __name__ == "__main__":
    main()
