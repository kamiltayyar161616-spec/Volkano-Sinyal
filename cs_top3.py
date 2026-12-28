"""ARB doğru skor (Betfair moneyway) — en çok para giren 1/2/3 skor nasıl sonuçlanıyor? SADECE OKUR.
Kapanış = maç başlamadan önceki son okuma (arb_ek ile aynı), pazarda en az 100 €. ROI: Betfair oranı × 0.95 (komisyon), 1 birim/skor."""
import json, sqlite3, sys
from collections import defaultdict
sys.path.insert(0, "/root/Volkano-Sinyal")
import arb_para as A
import arb_ek as E

c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=20)
SN = {m: (fh, fa, hh, ha) for m, fh, fa, hh, ha in c.execute("SELECT mid, fh, fa, hh, ha FROM eksonuc")}
KAP = {}
for mid, canli, t, ko, oj, pj in c.execute("SELECT mid, canli, t, ko, oran, para FROM eksnap WHERE pazar='cs' ORDER BY t"):
    if mid not in SN or canli:
        continue
    k = A._ko(ko)
    if k and t <= k.timestamp() + 120:
        KAP[mid] = (oj, pj)
M = []
for mid, (oj, pj) in KAP.items():
    O, V = json.loads(oj), json.loads(pj)
    top, R = E.analiz(O, V)
    if top < 100:
        continue
    R = sorted([z for z in R if z["para"] > 0], key=lambda z: -z["para"])
    if len(R) < 3:
        continue
    for z in R:
        z["ok"] = E.tuttu("cs", z["sec"], SN[mid])
    M.append({"top": top, "R": R})
print(f"maç {len(M)} (kapanışta en az 100 € ve 3+ skora para girmiş)\n")


def satir(ad, X, k):
    """X: maç listesi, k: kaç skor (1..3) oynanıyor; her skora 1 birim"""
    if not X:
        return
    n = len(X); yat = n * k
    tut = sum(1 for m in X if any(z["ok"] for z in m["R"][:k]))
    don = sum(z["oran"] * 0.95 for m in X for z in m["R"][:k] if z["ok"])
    bek = sum(sum(z["ih"] for z in m["R"][:k]) for m in X) / n
    print(f"  {ad:34} maç {n:5} · en az biri tuttu %{100*tut/n:4.1f} (oran beklentisi %{100*bek:4.1f}) · ROI {100*(don-yat)/yat:+6.1f}%")


print("== Kaç skor oynanırsa")
for k in (1, 2, 3):
    satir(f"en çok para giren {k} skor", M, k)

print("\n== Tek tek: 1. / 2. / 3. sıradaki skor")
for i in range(3):
    X = [m for m in M]
    n = len(X); w = sum(1 for m in X if m["R"][i]["ok"]); don = sum(m["R"][i]["oran"] * .95 for m in X if m["R"][i]["ok"])
    print(f"  {i+1}. sıra: tuttu %{100*w/n:4.1f} (beklenti %{100*sum(m['R'][i]['ih'] for m in X)/n:4.1f}) · ROI {100*(don-n)/n:+6.1f}%")

print("\n== Pazardaki toplam paraya göre (3 skor)")
for a, b in ((100, 1000), (1000, 5000), (5000, 20000), (20000, 1e12)):
    satir(f"{a:,.0f} – {b:,.0f} €", [m for m in M if a <= m["top"] < b], 3)

print("\n== 1. skorun para payına göre (3 skor)")
for a, b in ((0, .2), (.2, .3), (.3, .45), (.45, 1.01)):
    satir(f"1. skorun payı %{100*a:.0f}–{100*b:.0f}", [m for m in M if a <= m["R"][0]["pay"] < b], 3)

print("\n== 3 skorun para payı − ihtimal toplamı (3 skor; + = para orandan fazla yığılmış)")
for a, b in ((-1, 0), (0, .1), (.1, .2), (.2, 1)):
    satir(f"fark {100*a:+.0f}…{100*b:+.0f} puan", [m for m in M if a <= sum(z["pay"] - z["ih"] for z in m["R"][:3]) < b], 3)

print("\n== 1. sıradaki skor hangisi (en sık 10) — tek skor oynanırsa")
S = defaultdict(list)
for m in M:
    S[m["R"][0]["sec"]].append(m)
for sk, X in sorted(S.items(), key=lambda kv: -len(kv[1]))[:10]:
    n = len(X); w = sum(1 for m in X if m["R"][0]["ok"]); don = sum(m["R"][0]["oran"] * .95 for m in X if m["R"][0]["ok"])
    print(f"  {sk:5} maç {n:4} · tuttu %{100*w/n:4.1f} (beklenti %{100*sum(m['R'][0]['ih'] for m in X)/n:4.1f}) · ROI {100*(don-n)/n:+6.1f}%")
print("\n(Aynı veride çok dilim denendiği için tek tek parlayan dilimler şans olabilir — 200+ maçlık ve ileriye dönük tutan dilime güvenilir.)")
