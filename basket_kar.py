"""Basket botu gerçek bahis sonuçları — SADECE OKUR. Sonuç: maç sonu skoru (olay, Volkano/Goaloo teyitli). Vergi %12 kârdan.
Kırılımlar: çeyrek, duruş, pazar, oran, sinyal değeri, lig türü. Sonda oynanmayanların nedenleri."""
import sqlite3
from collections import defaultdict, Counter
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True)
R, bek = [], 0
for t, iid, mac, st, L, q, d, od, se0, sd0, se, sd, bt in c.execute("""SELECT datetime(b.t,'unixepoch','+3 hours'), b.iid, b.mac, b.pazar, b.cizgi, b.ceyrek, b.durus,
        COALESCE(b.kabul, b.oran), b.se, b.sd, o.se, o.sd, o.bitti FROM bahis b LEFT JOIN olay o ON o.iid=b.iid WHERE b.durum='oynandi' ORDER BY b.t"""):
    s = c.execute("SELECT deger, lig FROM sinyal WHERE iid=? AND se=? AND sd=? AND tip='ucuz' AND taraf='Alt' ORDER BY t LIMIT 1", (iid, se0, sd0)).fetchone() or (None, "")
    if not bt:
        bek += 1
        print(t[5:16], mac[:26], f"Ç{q}", "bekliyor")
        continue
    top = {140: se + sd, 615: se, 616: sd}[st]
    tut = top < L
    k = 0.5 * (od - 1) * 0.88 if tut else -0.5
    R.append(dict(tut=tut, k=k, od=od, q=q, d=d, st=st, dv=s[0], lig=s[1] or "", fark=L - top))
    print(t[5:16], f"{mac[:26]:<26}", f"Ç{q} {d:<5}", {140: "maç", 615: "ev", 616: "dep"}[st], f"Alt {L} @{od}", f"değer {s[0]}", f"| son {top} ({L - top:+.0f})", "✅" if tut else "❌", f"{k:+.2f}")
n = len(R)
if n:
    print(f"\n=== TOPLAM: {n} biten · {sum(r['tut'] for r in R)} kazandı ({100*sum(r['tut'] for r in R)/n:.0f}%) · net {sum(r['k'] for r in R):+.2f} € · ROI {100*sum(r['k'] for r in R)/(0.5*n):+.0f}% · ort. oran {sum(r['od'] for r in R)/n:.2f} · bekleyen {bek}")


def kir(ad, f):
    G = defaultdict(list)
    for r in R:
        G[f(r)].append(r)
    print(f"\n-- {ad} --")
    for g in sorted(G, key=str):
        X = G[g]
        print(f"  {str(g):<14} n {len(X):>3} · isabet {100*sum(x['tut'] for x in X)/len(X):>3.0f}% · net {sum(x['k'] for x in X):>+6.2f} € · ROI {100*sum(x['k'] for x in X)/(0.5*len(X)):>+4.0f}%")


if n:
    kir("ÇEYREK", lambda r: f"Ç{r['q']}")
    kir("DURUŞ", lambda r: r["d"])
    kir("PAZAR", lambda r: {140: "maç", 615: "ev", 616: "dep"}[r["st"]])
    kir("ORAN", lambda r: "<1.55" if r["od"] < 1.55 else "1.55-1.70" if r["od"] < 1.70 else "1.70+")
    kir("DEĞER", lambda r: "?" if r["dv"] is None else "≤0.55" if r["dv"] <= .55 else "0.55-0.60" if r["dv"] <= .60 else "0.60-0.66")
    kir("LİG (NCAA mı)", lambda r: "NCAA" if "NCAA" in r["lig"].upper() or "ABD" in r["lig"].upper() else "diğer")
print("\n-- OYNANMAYANLAR (neden) --")
for (d, ne), x in Counter((d, (ne or "")[:60]) for d, ne in c.execute("SELECT durum, neden FROM bahis WHERE durum!='oynandi'")).most_common(10):
    print(f"  {x:>3} × {d}: {ne}")
