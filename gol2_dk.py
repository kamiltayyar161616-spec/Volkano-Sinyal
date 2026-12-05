"""3+ Üst: sinyalden sonra 1. golün ve 2. golün dakikası (7M), RİSKLİ grup (≤50' + düşüş yok + en düşük değer 0.15–0.20) ve diğerleri (SADECE OKUR)"""
import re, time, statistics as S
import ucuz_bot as U
import m7_arsiv as A
from ucuz_deger3 import kumeler, dkf

K = kumeler(U.db())


def dusus_yok(k): return all(d is None or d < .05 for L, o, r, d in k["cizgi"])


def riskli(k): return k["dk"] < 50 and dusus_yok(k) and .15 <= k["dmin"] < .20


def goller(mid, g):
    """sinyal skorundan sonraki gollerin dakikaları"""
    if not mid:
        return None
    st, b = A.get(f"https://data.7mdt.com/goaldata/en/{mid}.js")
    time.sleep(.25)
    gl = A.goller_oku(b) if st == 200 and b else None
    if gl is None:
        return None
    return [dkf(d) for d, s in gl if re.match(r"^\d+-\d+$", str(s)) and sum(map(int, s.split("-"))) > g]


def med(L): return f"{S.median(L):.0f}" if L else "-"


def grup(ad, Y):
    print(f"\n== {ad}: {len(Y)} küme")
    a1, a12, kal = [], [], []
    for k in sorted(Y, key=lambda k: k["dk"]):
        G = goller(k["mid"], k["g"]) if k["ek"] > 0 else []
        if k["ek"] == 0:
            print(f"   ✗ {k['mac'][:34]:<34} {k['dk']:>4.0f}' {k['skor']}→{k['son']} · gol yok")
            continue
        if not G:
            print(f"   ? {k['mac'][:34]:<34} {k['dk']:>4.0f}' {k['skor']}→{k['son']} (+{k['ek']}) · 7M dakika yok")
            continue
        d1 = G[0] - k["dk"]
        a1.append(d1)
        t = f"1.gol {G[0]:.0f}' (+{d1:.0f} dk)"
        if len(G) > 1:
            d12 = G[1] - G[0]
            a12.append(d12)
            t += f" · 2.gol {G[1]:.0f}' (1.golden +{d12:.0f} dk)"
        else:
            kal.append(90 - G[0])
            t += f" · 2. gol YOK (1.golden sonra ~{90 - G[0]:.0f} dk kaldı)"
        print(f"   ✓ {k['mac'][:34]:<34} {k['dk']:>4.0f}' {k['skor']}→{k['son']} (+{k['ek']}) · {t} · tüm: {', '.join(f'{x:.0f}' for x in G)}")
    print(f"   ÖZET · sinyal→1.gol medyan {med(a1)} dk · 1.gol→2.gol medyan {med(a12)} dk (n={len(a12)})"
          f" · 2.gol ≤10dk {sum(x <= 10 for x in a12)}/{len(a12)} ≤20dk {sum(x <= 20 for x in a12)}/{len(a12)}"
          f" · 2.gol gelmeyende 1.golden sonra kalan süre medyan {med(kal)} dk")


grup("RİSKLİ (≤50' + düşüş yok + en düşük değer 0.15–0.20)", [k for k in K if riskli(k)])
grup("DİĞERLERİ", [k for k in K if not riskli(k)])
