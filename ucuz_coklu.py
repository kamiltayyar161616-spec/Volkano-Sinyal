"""Aynı anda (aynı tur ±40 sn, aynı skor) aynı maça kaç sinyal geldi -> sonuç. Salt okuma.
Kullanım: python3 ucuz_coklu.py"""
from collections import defaultdict
import json
import ucuz_bot as U


def main():
    c = U.db()
    try:
        U.ozet(c)
    except Exception as ex:
        print("sonuçlandırma hatası:", ex)
    R = c.execute("SELECT t, iid, mac, dk, g1, g2, sinyal, cz, oran, r, cizgiler, h, a FROM iz WHERE h IS NOT NULL ORDER BY t").fetchall()
    G = defaultdict(list)          # (iid, skor, yön) -> küme listesi
    for row in R:
        t, iid, mac, dk, g1, g2, sinyal, cz, oran, r, cj, h, a = row
        k = (iid, g1, g2, sinyal.split()[0])
        if G[k] and t - G[k][-1][-1][0] <= 40:
            G[k][-1].append(row)
        else:
            G[k].append([row])
    K = []                         # her (maç, skor, yön) için en kalabalık an
    for (iid, g1, g2, yon), kumeler in G.items():
        en = max(kumeler, key=len)
        t, _, mac, dk, *_r = en[0]
        h, a = en[0][11], en[0][12]
        cz = sorted({x[7] for x in en})
        od = {x[7]: x[8] for x in en}
        cj = json.loads(en[0][10] or "{}")
        g = g1 + g2
        K.append(dict(n=len(cz), t=t, mac=mac, dk=dk, skor=f"{g1}-{g2}", son=f"{h}-{a}", yon=yon, cz=cz, od=od, g=g, top=h + a,
                      ek=h + a - g, p1=cj.get(str(g + 0.5))))
    for yon in ("Üst", "Alt"):
        print(f"\n===== {yon}")
        for esik in (1, 2, 3, 4, 5):
            L = [k for k in K if k["yon"] == yon and (k["n"] == esik if esik < 5 else k["n"] >= 5)]
            if not L:
                continue
            ad = f"{esik}{'+' if esik == 5 else ''} sinyal"
            def oyna(sec):
                n = w = 0; net = 0.0
                for k in L:
                    cz = sec(k)
                    if cz is None:
                        continue
                    o = k["od"].get(cz) or (k["p1"] if cz == k["g"] + 0.5 else None)
                    if not o:
                        continue
                    kaz = k["top"] > cz if yon == "Üst" else k["top"] < cz
                    n += 1; w += kaz; net += (o - 1) if kaz else -1
                return f"{w}/{n} ROI {100 * net / n:+.0f}%" if n else "-"
            ort_ek = sum(k["ek"] for k in L) / len(L)
            if yon == "Üst":
                print(f"  {ad:9s} maç {len(L):3d} · sonradan ort gol {ort_ek:.2f} · gol geldi {sum(k['ek'] > 0 for k in L)}/{len(L)}"
                      f" | en alçak çizgi {oyna(lambda k: k['cz'][0])} | en yüksek {oyna(lambda k: k['cz'][-1])} | skor+1 gol {oyna(lambda k: k['g'] + 0.5)}")
            else:
                print(f"  {ad:9s} maç {len(L):3d} · sonradan ort gol {ort_ek:.2f} · gol gelmedi {sum(k['ek'] == 0 for k in L)}/{len(L)}"
                      f" | en yüksek çizgi {oyna(lambda k: k['cz'][-1])} | en alçak {oyna(lambda k: k['cz'][0])}")
    print("\n===== AYNI ANDA 3+ SİNYAL — MAÇLAR")
    for k in sorted((k for k in K if k["n"] >= 3), key=lambda k: k["t"]):
        cz = " ".join(f"{z:g}@{k['od'][z]}" for z in k["cz"])
        print(f"  {U.datetime.fromtimestamp(k['t'], U.TR):%d.%m %H:%M} {k['mac'][:32]:32s} {k['dk']:3.0f}' {k['skor']} {k['yon']} [{cz}] -> {k['son']} (+{k['ek']} gol)")


if __name__ == "__main__":
    main()
