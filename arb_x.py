"""30.12 (SADECE OKUR): para 1 ya da 2'ye yığılınca maç BERABERLİĞE mi gidiyor? 55 DNB seçiminde 23 beraberlik (%42) çıktı -> geniş sınama.
Kaynak: arb_para.db snap (1x2, maç önü SON kayıt: Betfair oranı + para) + sonuc. 'beklenen' = Betfair marjsız X ihtimali. yığılma = para payı − ihtimal.
Asıl sınama: o 55 maç ÇIKARILDIĞINDA da beraberlik fazla mı? X ROI: Volkano oranıyla %12 vergili (nowgoal eşleşen maçlar)."""
import json, sqlite3, sys
from datetime import datetime, timezone
sys.path.insert(0, "/root/Volkano-Sinyal")
import arb_para as A, uzlasi_basket as UB
c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True)
SO = {m: (h, a) for m, h, a in c.execute("SELECT mid, h, a FROM sonuc WHERE h IS NOT NULL")}
SO.update({m: (h, a) for m, h, a in c.execute("SELECT mid, h, a FROM sinyal WHERE pazar='1x2' AND h IS NOT NULL") if m not in SO})
D55 = {m for (m,) in c.execute("SELECT mid FROM gl WHERE pazar='DNB' AND vk IS NOT NULL AND sonuc IS NOT NULL")}
L = {}
for mid, t, ko, ev, dep, o, p in c.execute("SELECT mid, t, ko, ev, dep, oran, para FROM snap WHERE pazar='1x2' ORDER BY t"):
    k = A._ko(ko)
    if k and mid in SO and t < k.timestamp(): L[mid] = (k.timestamp(), ev, dep, o, p)
N = {}
for h, a, ko, vj in sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True).execute("SELECT home, away, kickoff_utc, volkano_json FROM ng_match WHERE volkano_json IS NOT NULL AND kickoff_utc > '2026-12-06'"):
    try:
        k = datetime.fromisoformat(str(ko).replace("Z", "+00:00")); k = k if k.tzinfo else k.replace(tzinfo=timezone.utc); v = json.loads(vj)
        for e, d in ((h or "", a or ""), (v.get("home") or "", v.get("away") or "")): N.setdefault(int(k.timestamp() // 3600), []).append((e, d, float(v["odds"][1])))
    except Exception: pass
R = []
for mid, (t, ev, dep, oj, pj) in L.items():
    try:
        O = {str(k).upper(): float(v) for k, v in json.loads(oj).items()}; P = {str(k).upper(): float(v) for k, v in json.loads(pj).items()}
        if set(O) != {"1", "X", "2"}: continue
        s = sum(1 / v for v in O.values()); q = {k: 1 / v / s for k, v in O.items()}; top = sum(P.values())
        if top <= 0: continue
        z = max("12", key=lambda k: P[k] / top - q[k]); h, a = SO[mid]
    except Exception: continue
    r = "1" if h > a else "X" if h == a else "2"; hr = int(t // 3600)
    vx = UB._bul(A._arb_ad(ev), A._arb_ad(dep), N.get(hr, []) + N.get(hr - 1, []) + N.get(hr + 1, []))
    R.append({"m": mid, "t": t, "x": r == "X", "px": q["X"], "f": P[z] / top - q[z], "e": P[z], "fx": P["X"] / top - q["X"], "bx": O["X"], "vx": vx, "w": r == z, "pw": q[z], "pz": q[z]})
R.sort(key=lambda r: r["t"]); m = R[len(R) // 2]["t"] if R else 0
print(f"1x2 sonuçlu maç {len(R)} · DNB'deki 55'ten burada {sum(r['m'] in D55 for r in R)}\n")
print(f"{'':34}{'maç':>5} {'berabere':>8} {'beklenen':>8} {'z':>5} | {'yığılan taraf kazandı/bekl.':>27} | {'X Volkano vergili':>20}   eski / yeni")


def satir(ad, Q):
    if len(Q) < 15: print(f"{ad:34}{len(Q):>5}  az"); return
    n = len(Q); e = sum(r["px"] for r in Q); v = sum(r["px"] * (1 - r["px"]) for r in Q) ** .5; V = [r for r in Q if r["vx"]]
    roi = lambda L: f"{100*sum((r['vx'] - 1) * .88 if r['x'] else -1 for r in L)/len(L):+.0f}%" if L else "-"
    print(f"{ad:34}{n:>5} {100*sum(r['x'] for r in Q)/n:>7.0f}% {100*e/n:>7.0f}% {(sum(r['x'] for r in Q)-e)/v:>+5.1f} | {100*sum(r['w'] for r in Q)/n:>14.0f}% / {100*sum(r['pw'] for r in Q)/n:.0f}%      | {roi(V):>8} ({len(V)} maç)   {roi([r for r in V if r['t'] < m])} / {roi([r for r in V if r['t'] >= m])}")


satir("HEPSİ", R); satir("DNB'deki maçlar", [r for r in R if r["m"] in D55]); B = [r for r in R if r["m"] not in D55]
print("\n-- o 55 maç HARİÇ (bağımsız sınama) --")
satir("yığılma ≥25 ve ≥10.000 €", [r for r in B if r["f"] >= .25 and r["e"] >= 10000]); satir("yığılma ≥25 ve <10.000 €", [r for r in B if r["f"] >= .25 and r["e"] < 10000])
for a, b in ((-9, .05), (.05, .15), (.15, .25), (.25, .35), (.35, .5), (.5, 9)): satir(f"yığılma {max(a,0)*100:.0f}-{min(b,1)*100:.0f} puan", [r for r in B if a <= r["f"] < b])
for a, b in ((0, 1000), (1000, 10000), (10000, 50000), (50000, 1e12)): satir(f"yığılma ≥15, para {a/1000:.0f}-{'∞' if b > 1e9 else int(b/1000)} bin €", [r for r in B if r["f"] >= .15 and a <= r["e"] < b])
print("\nz ≥ 2 = beraberlik beklenenden belirgin fazla.")
