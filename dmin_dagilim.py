"""3+ Üst kümelerinde EN DÜŞÜK değer dağılımı + 0.25 altı maç listesi (SADECE OKUR)"""
import ucuz_bot as U
from ucuz_deger3 import kumeler
K = kumeler(U.db())
B = [(0, .10), (.10, .15), (.15, .20), (.20, .25), (.25, .40), (.40, 9)]


def yuz(a, n): return f"%{round(100 * a / n)}" if n else "-"


def gs(k): return k["gol_sn"] if k["gol_sn"] is not None and k["gol_sn"] <= 3600 else None


print(f"Toplam {len(K)} küme\n== EN DÜŞÜK DEĞER BANTLARI")
print("bant        n  golYOK  +1    +2   ilk gol ≤1dk  ≤5dk  (gol_sn bilinen)")
for lo, hi in B:
    Y = [k for k in K if lo <= k["dmin"] < hi]
    n = len(Y)
    S = [gs(k) for k in Y if k["ek"] > 0 and gs(k) is not None]
    print(f"{lo:.2f}-{hi if hi < 9 else '∞':<5} {n:>3}  {yuz(sum(k['ek'] == 0 for k in Y), n):>5} {yuz(sum(k['ek'] >= 1 for k in Y), n):>5} {yuz(sum(k['ek'] >= 2 for k in Y), n):>5}"
          f"   {yuz(sum(s <= 60 for s in S), len(S)):>5}  {yuz(sum(s <= 300 for s in S), len(S)):>5}  ({len(S)})")

print("\n== EN DÜŞÜK DEĞER < 0.25 OLAN MAÇLAR (küçükten büyüğe)")
for k in sorted([k for k in K if k["dmin"] < .25], key=lambda k: k["dmin"]):
    d = max((x[3] or 0) for x in k["cizgi"])
    g = gs(k)
    gtxt = f"ilk gol +{g}sn" if g is not None and k["ek"] > 0 else ("gol yok" if k["ek"] == 0 else "ilk gol ?")
    cz = " ".join(f"Ü{L}@{o}({r})" for L, o, r, _ in k["cizgi"])
    print(f"{'✓' if k['ek'] else '✗'} {k['dmin']:.3f} · {k['mac'][:34]:<34} {k['dk']:>2}' {k['skor']}→{k['son']} (+{k['ek']}) · düşüş {'VAR' if d >= .05 else 'yok'} · {gtxt} · {cz}")
