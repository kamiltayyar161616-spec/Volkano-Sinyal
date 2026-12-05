"""Ucuz A/Ü 3+ Üst sinyali — DEĞER (iddaa oranı × Pinnacle ihtimali) ile sonraki golün DAKİKASI ilişkisi + gol OLMAYAN maçlar (SADECE OKUR).
python3 ucuz_deger3.py           -> ekran özeti + static/ucuz_deger3.txt (maç maç tam liste)
gol_sn = iddaa skor takibinden sinyal ile ilk gol arası saniye (30 sn hassasiyet); yoksa 7M gol dakikası."""
import os, re, time
from collections import defaultdict

import ucuz_bot as U
import m7_arsiv as A

KOK = os.path.dirname(os.path.abspath(__file__))


def dkf(x):
    m = re.match(r"(\d+)(?:\+(\d+))?", str(x))
    return int(m.group(1)) + (int(m.group(2)) / 10 if m.group(2) else 0) if m else None


def kumeler(c):
    R = c.execute("""SELECT t, iid, mac, lig, dk, g1, g2, cz, oran, adil, r, idd_dus, gol_sn, kirmizi, mid, h, a FROM iz
                     WHERE h IS NOT NULL AND sinyal LIKE 'Üst%' ORDER BY t""").fetchall()
    G = defaultdict(list)
    for x in R:
        k = (x[1], x[5], x[6])
        if G[k] and x[0] - G[k][-1][-1][0] <= 40:
            G[k][-1].append(x)
        else:
            G[k].append([x])
    K = []
    for (iid, g1, g2), L in G.items():
        en = max(L, key=lambda k_: len({x[7] for x in k_}))
        cz = {}
        for x in en:
            cz.setdefault(x[7], x)
        if len(cz) < 3:
            continue
        x0 = en[0]
        g = g1 + g2
        h, a = x0[15], x0[16]
        GS = [x[12] for x in en if x[12] is not None]
        K.append({"t": x0[0], "iid": iid, "mac": x0[2], "lig": x0[3] or "", "dk": x0[4], "skor": f"{g1}-{g2}", "g": g, "son": f"{h}-{a}",
                  "ek": h + a - g, "kirmizi": x0[13], "mid": x0[14], "gol_sn": min(GS) if GS else None,
                  "cizgi": sorted(((L, x[8], x[10], x[11]) for L, x in cz.items())),     # (çizgi, iddaa oranı, değer, iddaa düşüşü)
                  "dmin": min(x[10] for x in cz.values() if x[10] is not None)})
    return K


def m7_gol(mid, g, dk):
    """7M gol listesinden sinyal skorundan SONRAki ilk golün dakikası"""
    if not mid:
        return None
    st, b = A.get(f"https://data.7mdt.com/goaldata/en/{mid}.js")
    time.sleep(0.25)
    gl = A.goller_oku(b) if st == 200 and b else None
    for d, s in gl or []:
        if re.match(r"^\d+-\d+$", str(s)) and sum(map(int, s.split("-"))) > g:
            return dkf(d)
    return None


def main():
    c = U.db()
    K = kumeler(c)
    for k in K:
        if k["ek"] > 0 and k["gol_sn"] is not None and k["gol_sn"] <= 3600:
            k["bek"] = round(k["gol_sn"] / 60, 1)                        # iddaa skor takibi (en hassas)
        elif k["ek"] > 0:
            d = m7_gol(k["mid"], k["g"], k["dk"])
            k["bek"] = round(d - k["dk"], 1) if d is not None else None
        else:
            k["bek"] = None
    out = []
    p = out.append
    n = len(K)
    p(f"=== UCUZ A/Ü 3+ ÜST · {n} biten maç · sinyalden sonra gol olmayan {sum(1 for k in K if k['ek'] == 0)}")
    BEK = ((0, 1, "≤1 dk"), (1, 5, "1–5 dk"), (5, 10, "5–10 dk"), (10, 15, "10–15 dk"), (15, 30, "15–30 dk"), (30, 999, "30+ dk"))

    def tablo(ad, Y):
        if not Y:
            return
        m = len(Y)
        sat = " · ".join(f"{bad} %{100 * sum(1 for k in Y if k['bek'] is not None and a <= k['bek'] < b) / m:.0f}" for a, b, bad in BEK)
        yok = 100 * sum(1 for k in Y if k["ek"] == 0) / m
        p(f"  {ad:30} {m:3} maç · ilk gol: {sat} · GOL YOK %{yok:.0f} · +2 gol %{100 * sum(1 for k in Y if k['ek'] >= 2) / m:.0f}")

    p("\n--- EN DÜŞÜK DEĞER (kümedeki en ucuz çizgi) → sonraki ilk golün süresi")
    for a, b, ad in ((0, 0.20, "değer <0.20"), (0.20, 0.25, "0.20–0.25"), (0.25, 0.30, "0.25–0.30"), (0.30, 0.40, "0.30–0.40"), (0.40, 9, "0.40+")):
        tablo(ad, [k for k in K if a <= k["dmin"] < b])
    p("\n--- SKOR+1.5 ÜST ÇİZGİSİNİN DEĞERİ (2 gol daha gereken çizgi; örn. 0-3'te Üst 4.5)")
    for a, b, ad in ((0, 0.30, "değer <0.30"), (0.30, 0.40, "0.30–0.40"), (0.40, 0.50, "0.40–0.50"), (0.50, 9, "0.50+")):
        tablo(ad, [k for k in K if any(abs(L - (k["g"] + 1.5)) < 1e-9 and r is not None and a <= r < b for L, o, r, d in k["cizgi"])])
    p("\n--- SİNYAL DAKİKASI")
    for a, b, ad in ((0, 31, "0–30. dk"), (31, 61, "31–60. dk"), (61, 200, "61+. dk")):
        tablo(ad, [k for k in K if a <= k["dk"] < b])
    p("\n--- KAZANAN ÇİZGİLERİN DEĞERİ (sinyal veren her çizgi tek tek: tuttu mu?)")
    for rel in (1.5, 2.5, 3.5, 4.5):
        X = [(r, k["ek"] + k["g"] > L) for k in K for L, o, r, d in k["cizgi"] if abs(L - k["g"] - rel) < 1e-9 and r is not None]
        if X:
            W = sorted(r for r, w in X if w); Lz = sorted(r for r, w in X if not w)
            med = lambda Z: f"{Z[len(Z) // 2]:.2f}" if Z else "-"
            p(f"  skor+{rel:g} Üst: {len(X)} sinyal · tuttu {len(W)} (%{100 * len(W) / len(X):.0f}) · tutanların değer ortancası {med(W)} · tutmayanların {med(Lz)}")
    p("\n=== SİNYALDEN SONRA GOL OLMAYAN MAÇLAR")
    for k in [k for k in K if k["ek"] == 0]:
        p(f"  {U.datetime.fromtimestamp(k['t'], U.TR):%d.%m %H:%M} {k['mac']} ({k['lig']}) · sinyal {k['dk']:.0f}' {k['skor']} → son {k['son']}"
          f"{' · 🟥 kırmızı ' + str(k['kirmizi']) if k['kirmizi'] else ''}")
        p("      çizgiler: " + " · ".join(f"Ü{L:g} @{o} değer {r} düşüş {'%' + str(round(100 * d)) if d is not None else '-'}" for L, o, r, d in k["cizgi"]))
    tam = list(out) + ["", "=== TÜM MAÇLAR (sinyal dk · skor → son · ilk gol kaç dk sonra · çizgi değerleri)"]
    for k in sorted(K, key=lambda k: k["t"]):
        tam.append(f"  {U.datetime.fromtimestamp(k['t'], U.TR):%d.%m %H:%M} {k['mac'][:34]:34} {k['dk']:3.0f}' {k['skor']} → {k['son']} (+{k['ek']}) · ilk gol "
                   + (f"{k['bek']} dk sonra" if k["bek"] is not None else ("YOK" if k["ek"] == 0 else "?")) + " · "
                   + " ".join(f"Ü{L:g}:{r}" for L, o, r, d in k["cizgi"]))
    os.makedirs(os.path.join(KOK, "static"), exist_ok=True)
    open(os.path.join(KOK, "static", "ucuz_deger3.txt"), "w").write("\n".join(tam))
    print("\n".join(out)); print("\nTam liste: http://178.104.193.71:8080/static/ucuz_deger3.txt")


if __name__ == "__main__":
    main()
