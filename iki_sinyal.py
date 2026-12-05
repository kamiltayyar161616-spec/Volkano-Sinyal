"""06.12 kullanıcı: AYNI ANDA 2 Üst sinyali (aynı maç+skor, 40 sn içinde tam 2 farklı çizgi; o skorda 3+ olmamış) —
3+ için yapılan bütün hesaplar: sonraki gol sayısı, düşüş var/yok, dakika, en düşük değer bandı, riskli desen,
ilk gol / 2. gol dakikası (iddaa gol_sn, yoksa 7M), sinyal anındaki iddaa oranıyla skor+1.5 / skor+2.5 Üst kâr-zarar. (SADECE OKUR)
python3 iki_sinyal.py      (karşılaştırma için 3+ satırları da basar)"""
import re, time, statistics as S
from collections import defaultdict
import ucuz_bot as U
import m7_arsiv as A
from ucuz_deger3 import dkf

c = U.db()


def kumeler(n_ist):
    """n_ist=2 -> tam 2 çizgi (o skorda hiç 3+ yok), n_ist=3 -> 3+"""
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
        if (n_ist == 2 and len(cz) != 2) or (n_ist == 3 and len(cz) < 3):
            continue
        x0 = en[0]
        g = g1 + g2
        h, a = x0[15], x0[16]
        GS = [x[12] for x in en if x[12] is not None]
        K.append({"mac": x0[2], "lig": x0[3] or "", "dk": x0[4], "skor": f"{g1}-{g2}", "g": g, "son": f"{h}-{a}", "ek": h + a - g,
                  "mid": x0[14], "gol_sn": min(GS) if GS else None,
                  "cizgi": sorted(((L, x[8], x[10], x[11]) for L, x in cz.items())),
                  "dmin": min(x[10] for x in cz.values() if x[10] is not None)})
    return K


def dus(k): return any(d is not None and d >= .05 for L, o, r, d in k["cizgi"])
def riskli(k): return k["dk"] < 50 and not dus(k) and .15 <= k["dmin"] < .20
def oran(k, f): return next((o for L, o, r, d in k["cizgi"] if abs(L - k["g"] - f) < 1e-9), None)
def y(a, n): return f"%{round(100 * a / n):>3}" if n else "   -"
def med(L): return f"{S.median(L):.0f}" if L else "-"


_M7 = {}
def goller(k):
    if not k["mid"]:
        return None
    if k["mid"] not in _M7:
        st, b = A.get(f"https://data.7mdt.com/goaldata/en/{k['mid']}.js")
        time.sleep(.25)
        _M7[k["mid"]] = A.goller_oku(b) if st == 200 and b else None
    gl = _M7[k["mid"]]
    if gl is None:
        return None
    return [dkf(d) for d, s in gl if re.match(r"^\d+-\d+$", str(s)) and sum(map(int, s.split("-"))) > k["g"]]


def satir(ad, Y):
    n = len(Y)
    if not n:
        print(f"  {ad:<30} n= 0"); return
    s = (f"  {ad:<30} n={n:>3} · golYOK {y(sum(k['ek'] == 0 for k in Y), n)} · +1 {y(sum(k['ek'] >= 1 for k in Y), n)}"
         f" · +2 {y(sum(k['ek'] >= 2 for k in Y), n)} · +3 {y(sum(k['ek'] >= 3 for k in Y), n)}")
    for f, gerek, ad2 in ((1.5, 2, "s+1.5"), (2.5, 3, "s+2.5")):
        B = [(oran(k, f), k["ek"] >= gerek) for k in Y if oran(k, f)]
        if B:
            kar = sum((o - 1) if w else -1 for o, w in B)
            s += f" | {ad2}: {len(B)} oyun ort {sum(o for o, w in B) / len(B):.2f} ROI %{round(100 * kar / len(B)):+d}"
    print(s)


def tablo(baslik, K):
    print(f"\n######## {baslik}: {len(K)} küme")
    satir("HEPSİ", K)
    print(" -- düşüş");                satir("düşüş VAR", [k for k in K if dus(k)]); satir("düşüş yok", [k for k in K if not dus(k)])
    print(" -- sinyal dakikası")
    for a_, b_ in ((0, 31), (31, 50), (50, 61), (61, 99)):
        satir(f"{a_}-{b_ - 1}'", [k for k in K if a_ <= k["dk"] < b_])
    print(" -- en düşük değer")
    for a_, b_ in ((0, .10), (.10, .15), (.15, .20), (.20, .25), (.25, .40), (.40, 9)):
        satir(f"{a_:.2f}-{b_ if b_ < 9 else '∞'}", [k for k in K if a_ <= k["dmin"] < b_])
    print(" -- desen");                satir("riskli (≤50' düşüş yok 0.15-0.20)", [k for k in K if riskli(k)])
    satir("riskli HARİÇ", [k for k in K if not riskli(k)])
    satir("≥50' veya düşüş VAR veya ≥0.25", [k for k in K if k["dk"] >= 50 or dus(k) or k["dmin"] >= .25])


def zaman(baslik, K):
    print(f"\n######## {baslik}: GOL ZAMANI (7M)")
    for ad, Y in (("HEPSİ", K), ("sinyal <50'", [k for k in K if k["dk"] < 50]), ("sinyal ≥50'", [k for k in K if k["dk"] >= 50]),
                  ("değer ≥0.25", [k for k in K if k["dmin"] >= .25]), ("riskli", [k for k in K if riskli(k)])):
        a1, a12, yok2 = [], [], 0
        for k in Y:
            if k["ek"] == 0:
                continue
            G = goller(k)
            if not G:
                if k["gol_sn"] is not None and k["gol_sn"] <= 3600:
                    a1.append(k["gol_sn"] / 60)
                continue
            a1.append(G[0] - k["dk"])
            if len(G) > 1:
                a12.append(G[1] - G[0])
            else:
                yok2 += 1
        n2 = len(a12) + yok2
        print(f"  {ad:<14} sinyal→1.gol medyan {med(a1)} dk · ≤1dk {y(sum(x <= 1 for x in a1), len(a1))} ≤3dk {y(sum(x <= 3 for x in a1), len(a1))}"
              f" ≤10dk {y(sum(x <= 10 for x in a1), len(a1))} (n={len(a1)}) · 1.gol→2.gol medyan {med(a12)} dk · 2.gol ≤10dk {y(sum(x <= 10 for x in a12), n2)}"
              f" ≤20dk {y(sum(x <= 20 for x in a12), n2)} hiç yok {y(yok2, n2)} (n={n2})")


K2, K3 = kumeler(2), kumeler(3)
tablo("AYNI ANDA 2 SİNYAL", K2)
tablo("3+ (karşılaştırma)", K3)
zaman("2 SİNYAL", K2)
zaman("3+", K3)
print("\n######## 2 SİNYAL · GOL OLMAYANLAR")
for k in sorted([k for k in K2 if k["ek"] == 0], key=lambda k: k["dk"]):
    print(f"  ✗ {k['mac'][:34]:<34} {k['dk']:>3.0f}' {k['skor']}→{k['son']} · düşüş {'VAR' if dus(k) else 'yok'} · en düşük değer {k['dmin']:.3f} · "
          + " ".join(f"Ü{L}@{o}({r})" for L, o, r, d in k["cizgi"]))
