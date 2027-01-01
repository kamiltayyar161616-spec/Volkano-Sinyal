"""Basket Ucuz Alt +4/+5/+6 bulgusu gerçek mi? SADECE OKUR, bahis yok. Gerçek (taze) Volkano oranı, oran ≥1.50, vergi %12 kârdan.
Eski/yeni yarı, maç başına tek bahis, pazar, duruş, oran aralığı. ± = maçlar yeniden çekilerek bulunan %95 oynama payı (aynı maçın bahisleri birlikte)."""
import json, os, random, sqlite3, time
from collections import defaultdict
D = os.environ.get("SAHA_DATA", "/root/Volkano-Sinyal/data") + "/"; random.seed(1)
c = sqlite3.connect(f"file:{D}basket.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
R, gor = [], set()
for s in c.execute("SELECT iid,t,dk,pazar,son_se,son_sd,vk_taze FROM sinyal WHERE tip='ucuz' AND taraf='Alt' AND pazar!=64 AND sonuc_t IS NOT NULL AND kesin IN (1,2) AND vk_taze IS NOT NULL ORDER BY t"):
    dk = s["dk"] or ""; a = (s["iid"], dk[:2])
    if a in gor or s["pazar"] not in (140, 615, 616): continue
    gor.add(a)
    try: sn = int(dk.split("⏸")[1].replace("sn", "")) if "⏸" in dk else 60
    except ValueError: sn = 60
    top = {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}[s["pazar"]]; z = json.loads(s["vk_taze"])
    for k in range(7):
        v = z.get(f"+{k}")
        if isinstance(v, list) and v[1] >= 1.5 and top != v[0]:
            R.append(dict(i=s["iid"], t=s["t"], c=dk[:2], k=k, d="mola" if sn < 100 else "çeyrek arası" if sn < 300 else "devre arası", p="maç toplamı" if s["pazar"] == 140 else "takım toplamı", o=v[1], w=top < v[0], r=(v[1] - 1) * .88 if top < v[0] else -1))
def yaz(ad, X):
    if len(X) < 10: return
    M = defaultdict(list); [M[x["i"]].append(x["r"]) for x in X]; M = [(sum(v), len(v)) for v in M.values()]; B = []
    for _ in range(600): q = random.choices(M, k=len(M)); B.append(sum(a for a, _ in q) / sum(b for _, b in q))
    B.sort(); n = len(X); f = lambda Y: f"{100 * sum(x['r'] for x in Y) / len(Y):+.0f}%({len(Y)})" if Y else "-"
    print(f"  {ad:30}{n:>5} bahis {len(M):>4} maç · tuttu %{100 * sum(x['w'] for x in X) / n:.0f} · ort. oran {sum(x['o'] for x in X) / n:.2f} · ROI {100 * sum(x['r'] for x in X) / n:+.1f}% ({100 * B[14]:+.0f} .. {100 * B[585]:+.0f}) · eski {f([x for x in X if x['t'] < ORTA])} yeni {f([x for x in X if x['t'] >= ORTA])}")
T = sorted(x["t"] for x in R); ORTA = T[len(T) // 2] if T else 0; g = lambda t: time.strftime("%d.%m", time.gmtime(t + 10800))
if T: print(f"kayıt {g(T[0])} - {g(T[-1])}, ikiye bölme {g(ORTA)} · maç {len({x['i'] for x in R})}")
for k in (3, 4, 5, 6):
    X = [x for x in R if x["k"] == k]; print(f"\nALT +{k}"); yaz("hepsi", X); ilk = {}; [ilk.setdefault(x["i"], x) for x in X]; yaz("maç başına tek (ilk)", list(ilk.values()))
    for a in ("d", "p", "c"): [yaz(v, [x for x in X if x[a] == v]) for v in sorted({x[a] for x in X})]
    for a, b in ((1.5, 1.65), (1.65, 1.85), (1.85, 99)): yaz(f"oran {a}-{b}" if b < 9 else f"oran {a}+", [x for x in X if a <= x["o"] < b])
try:
    R = [dict(i=r[0], t=r[1], o=r[2], w=r[4] + r[5] < r[3], r=(r[2] - 1) * .88 if r[4] + r[5] < r[3] else -1, f=abs(r[6])) for r in sqlite3.connect(f"file:{D}iddaa_uzlasi_basket3.db?mode=ro", uri=True).execute("SELECT iid,t,vk,cizgi,h,a,fark FROM s WHERE taraf='Alt' AND vk IS NOT NULL AND h IS NOT NULL AND h+a!=cizgi")]
    T = sorted(x["t"] for x in R); ORTA = T[len(T) // 2] if T else 0; print("\nCANLI UZLAŞI, ALT tarafı, Volkano oranıyla (vergi düşülmüş)"); yaz("hepsi", R)
except Exception as e: print("canlı uzlaşı okunamadı:", e)
