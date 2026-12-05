"""03.12 kullanıcı: Ucuz A/Ü'de aynı anda 3+ Üst sinyali gelen maçlar — sinyalden SONRA kaç gol oldu (0 / 1 / 2 / 3+)
ve o andaki iddaa oranlarıyla hangi bahis kazandırırdı: Üst +0.5 (1+ gol), Üst +1.5 (2+ gol), Alt +2.5 (en fazla 2 gol), Alt +3.5.
SALT OKUR. Kullanım: python3 ucuz_3lu.py [liste]"""
import json, sys
from collections import defaultdict

import ucuz_bot as U


def cizgi_oranlari(cj):
    """iz.cizgiler -> {çizgi: (üst, alt)} (eski kayıtlar sözlük, yeniler liste)"""
    try:
        v = json.loads(cj or "{}")
    except Exception:
        return {}
    if isinstance(v, list):
        return {float(x["c"]): (x.get("ust"), x.get("alt")) for x in v if "c" in x}
    return {float(k): (o, None) for k, o in v.items()}


def kumeler(c):
    R = c.execute("SELECT t, iid, mac, dk, g1, g2, sinyal, cz, oran, cizgiler, h, a, adil, r, idd_dus FROM iz WHERE h IS NOT NULL AND sinyal LIKE 'Üst%' ORDER BY t").fetchall()
    G = defaultdict(list)
    for row in R:
        k = (row[1], row[4], row[5])
        if G[k] and row[0] - G[k][-1][-1][0] <= 40:
            G[k][-1].append(row)
        else:
            G[k].append([row])
    K = []
    for (iid, g1, g2), L in G.items():
        en = max(L, key=lambda k_: len({x[7] for x in k_}))
        n = len({x[7] for x in en})
        if n < 3:
            continue
        t, _, mac, dk, *_r = en[0]
        h, a = en[0][10], en[0][11]
        CZ = {}
        for x in en:                       # aynı kümedeki satırların çizgi oranları (ilk görülen)
            for z, oa in cizgi_oranlari(x[9]).items():
                CZ.setdefault(z, oa)
        g = g1 + g2
        AD = {x[7]: x[12] for x in en if x[12]}      # sinyal veren çizgilerin Pinnacle adil Üst oranı
        alt = min(en, key=lambda x: x[7])                     # sinyal veren EN ALT Üst çizgisi
        RR = [x[13] for x in en if x[13] is not None]; DD = [x[14] for x in en if x[14] is not None]
        K.append(dict(t=t, mac=mac, dk=dk, skor=f"{g1}-{g2}", son=f"{h}-{a}", n=n, g=g, ek=h + a - g, CZ=CZ, AD=AD,
                      deger=min(RR) if RR else None, od=alt[8], dus=max(DD) if DD else None))
    return K


BAHIS = (("Üst +0.5 (1+ gol)", 0.5, "ust"), ("Üst +1.5 (2+ gol)", 1.5, "ust"), ("Üst +2.5 (3+ gol)", 2.5, "ust"),
         ("Alt +2.5 (en çok 2 gol)", 2.5, "alt"), ("Alt +3.5 (en çok 3 gol)", 3.5, "alt"))


def tablo(ad, K):
    if not K:
        return
    n = len(K)
    d = [sum(1 for k in K if k["ek"] == i) for i in range(3)] + [sum(1 for k in K if k["ek"] >= 3)]
    print(f"\n== {ad} · {n} maç · sinyalden sonra gol: 0 → {d[0]} · 1 → {d[1]} · 2 → {d[2]} · 3+ → {d[3]}"
          f"  (1+ gol %{100 * (n - d[0]) / n:.0f} · 2+ gol %{100 * (d[2] + d[3]) / n:.0f} · 3+ gol %{100 * d[3] / n:.0f})")
    bb = lambda w: f"{n / w:.2f}" if w else "-"
    print(f"   BAŞA BAŞ ORAN (bunun üstünde oynanırsa kâr):  +1 gol ≥ {bb(n - d[0])} · +2 gol ≥ {bb(d[2] + d[3])} · +3 gol ≥ {bb(d[3])}")
    for bad, ek, yon in BAHIS:
        o_n = w = 0; net = 0.0; top_o = 0.0
        for k in K:
            o = (k["CZ"].get(k["g"] + ek) or (None, None))[0 if yon == "ust" else 1]
            if not o:
                continue
            kaz = k["ek"] > ek if yon == "ust" else k["ek"] < ek
            o_n += 1; w += kaz; net += (o - 1) if kaz else -1; top_o += o
        pn = pw = 0; pnet = 0.0; pto = 0.0
        if yon == "ust":
            for k in K:
                o = k["AD"].get(k["g"] + ek)
                if o:
                    kaz = k["ek"] > ek
                    pn += 1; pw += kaz; pnet += (o - 1) if kaz else -1; pto += o
        pin = f" | Pinnacle adil: {pw}/{pn} ort {pto / pn:4.2f} ROI %{100 * pnet / pn:+4.0f}" if pn else ""
        if o_n:
            print(f"   {bad:24} iddaa oranı olan {o_n:3} · tuttu {w:3} (%{100 * w / o_n:3.0f}) · ort oran {top_o / o_n:4.2f} · ROI %{100 * net / o_n:+4.0f}{pin}")
        elif pin:
            print(f"   {bad:24} iddaa oranı yok{pin}")


def main():
    c = U.db()
    try:
        U.ozet(c)
    except Exception:
        pass
    K = kumeler(c)
    print("=== UCUZ A/Ü · AYNI ANDA 3+ ÜST SİNYALİ · sinyalden sonraki goller (biten maçlar) ===")
    tablo("HEPSİ", K)
    for a, b in ((0, 31), (31, 61), (61, 76), (76, 200)):
        tablo(f"sinyal {a}–{b - 1 if b < 200 else '90+'}. dk", [k for k in K if a <= k["dk"] < b])
    for g in (0, 1, 2):
        tablo(f"sinyal anında {g} gol", [k for k in K if k["g"] == g])
    tablo("sinyal anında 3+ gol", [k for k in K if k["g"] >= 3])
    for a, b in ((0, 61), (0, 71)):
        tablo(f"sinyal {a}–{b - 1}. dk (erken)", [k for k in K if a <= k["dk"] < b])
    for n in (3, 4):
        tablo(f"{n}{'+' if n == 4 else ''} sinyal", [k for k in K if (k["n"] == n if n == 3 else k["n"] >= n)])
    if "liste" in sys.argv[1:]:
        print("\n=== MAÇLAR")
        for k in sorted(K, key=lambda k: k["t"]):
            o = lambda e, y: (k["CZ"].get(k["g"] + e) or (None, None))[y]
            print(f"  {U.datetime.fromtimestamp(k['t'], U.TR):%d.%m %H:%M} {k['mac'][:30]:30} {k['dk']:3.0f}' {k['skor']} -> {k['son']} (+{k['ek']})"
                  f" · iddaa Ü+0.5 {o(0.5, 0)} Ü+1.5 {o(1.5, 0)} · Pinnacle Ü+0.5 {k['AD'].get(k['g'] + 0.5)} Ü+1.5 {k['AD'].get(k['g'] + 1.5)}")


if __name__ == "__main__":
    main()
