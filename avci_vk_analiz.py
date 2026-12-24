"""Avcı Volkano kasası neden eksiye gidiyor — SADECE OKUR. data/avci/avci.db (vk_bahis + vk_sinyal) ve aynı sinyallerin 1xBet kuponları (bahis).
Kırılım: oran bandı, taraf (1/X/2), Volkano farkı (adil üstü %), tutar; kasa seyri; aynı maç+taraf 1xBet sonucuyla karşılaştırma.
Volkano net: vergi %12 sadece TOPLAM kârdan (kullanıcı kuralı) — burada bahis başı brüt + toplamda vergi gösterilir."""
import glob, os, sqlite3
from collections import defaultdict
yol = next((p for p in glob.glob("/root/Volkano-Sinyal/data/avci*/avci.db") + glob.glob("/root/Volkano-Sinyal/data/avci.db") if os.path.exists(p)), None)
c = sqlite3.connect(f"file:{yol}?mode=ro", uri=True)
print("db:", yol)
kol = [r[1] for r in c.execute("PRAGMA table_info(vk_bahis)")]
print("vk_bahis kolonlar:", kol)
R = c.execute("""SELECT b.mid, b.taraf, b.at, b.oran, b.p, b.tutar, b.durum, b.getiri, s.ev, s.dep, s.lig, s.fark, s.pin_adil, s.dusus
                 FROM vk_bahis b LEFT JOIN vk_sinyal s ON s.mid=b.mid AND s.taraf=b.taraf ORDER BY b.at""").fetchall()
try:
    X = {(m, t): (d, g, tu, o) for m, t, d, g, tu, o in c.execute("SELECT mid, taraf, durum, getiri, tutar, oran FROM bahis")}
except Exception as ex:
    X = {}; print("1xBet bahis tablosu okunamadı:", ex, [r[1] for r in c.execute("PRAGMA table_info(bahis)")])
B = []
for mid, taraf, at, o, p, tu, d, g, ev, dep, lig, fark, adil, dus in R:
    if d not in ("kazandı", "kaybetti"):
        continue
    B.append(dict(mid=mid, taraf=taraf, at=at, o=o, p=p, tu=tu, w=d == "kazandı", net=(g or 0) - tu, mac=f"{ev} - {dep}", fark=fark, x=X.get((mid, taraf))))
acik = sum(1 for r in R if r[6] not in ("kazandı", "kaybetti"))
n = len(B)
yat = sum(b["tu"] for b in B); net = sum(b["net"] for b in B)
print(f"\nBİTEN {n} · açık {acik} · kazanan {sum(b['w'] for b in B)} ({100*sum(b['w'] for b in B)/max(1,n):.0f}%) · yatan {yat:.2f} € · brüt net {net:+.2f} € · vergi sonrası {net*(0.88 if net > 0 else 1):+.2f} € · ROI {100*net/max(1,yat):+.1f}%")
print(f"beklenen isabet (Pinnacle adil p ort.) {100*sum(b['p'] for b in B)/max(1,n):.0f}% · ort oran {sum(b['o'] for b in B)/max(1,n):.2f} · ort tutar {yat/max(1,n):.2f} €")


def kir(ad, f):
    G = defaultdict(list)
    for b in B:
        G[f(b)].append(b)
    print(f"\n-- {ad} --")
    for k in sorted(G, key=str):
        L = G[k]; y = sum(x["tu"] for x in L)
        print(f"  {str(k):<12} n {len(L):>3} · isabet {100*sum(x['w'] for x in L)/len(L):>3.0f}% (beklenen {100*sum(x['p'] for x in L)/len(L):.0f}%) · yatan {y:>7.2f} · net {sum(x['net'] for x in L):>+7.2f} € · ROI {100*sum(x['net'] for x in L)/y:>+5.0f}%")


kir("ORAN", lambda b: "a <1.60" if b["o"] < 1.6 else "b 1.60-2.20" if b["o"] < 2.2 else "c 2.20-3.50" if b["o"] < 3.5 else "d 3.50+")
kir("TARAF", lambda b: b["taraf"])
kir("ADİL ÜSTÜ FARK", lambda b: "?" if b["fark"] is None else "a <%10" if b["fark"] < .10 else "b %10-20" if b["fark"] < .20 else "c %20-35" if b["fark"] < .35 else "d %35+")
kir("TUTAR", lambda b: "a <2€" if b["tu"] < 2 else "b 2-5€" if b["tu"] < 5 else "c 5€+")
x = [b for b in B if b["x"] and b["x"][0] in ("kazandı", "kaybetti")]
if x:
    print(f"\n-- AYNI SİNYAL 1xBet'te -- n {len(x)} · 1xBet isabet {100*sum(b['x'][0]=='kazandı' for b in x)/len(x):.0f}% · Volkano isabet {100*sum(b['w'] for b in x)/len(x):.0f}%"
          f" · ort oran 1xBet {sum(b['x'][3] for b in x)/len(x):.2f} / Volkano {sum(b['o'] for b in x)/len(x):.2f}"
          f" · ROI 1xBet {100*sum((b['x'][1] or 0)-b['x'][2] for b in x)/sum(b['x'][2] for b in x):+.0f}% / Volkano {100*sum(b['net'] for b in x)/sum(b['tu'] for b in x):+.0f}%")
print("\n-- KASA SEYRİ (her 10 bahiste) --")
k = 100.0
for i, b in enumerate(B, 1):
    k += b["net"]
    if i % 10 == 0 or i == n:
        print(f"  {i:>3}. bahis {b['at'][:16]} · kasa {k:.2f} €")
print("\n-- EN BÜYÜK 8 KAYIP --")
for b in sorted(B, key=lambda b: b["net"])[:8]:
    print(f"  {b['at'][:16]} {b['mac'][:32]:<32} {b['taraf']} @{b['o']} tutar {b['tu']:.2f} · fark {b['fark']}")
