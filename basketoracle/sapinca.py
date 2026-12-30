"""SADECE OKUR. Model ile piyasa ayrışınca kim haklı çıkıyor? python3 sapinca.py /root/sofa-proxy
Piyasa: 1xBet maç öncesi kaydı (oranlı) ve ayrıca NowGoal çizgisi. Vergi: kârın %12'si."""
import glob, json, math, sys
from statistics import median, mean
D = sys.argv[1]; sys.path.insert(0, D)
import basketball_api as B, value_hunting_basket as V
M = []
for f in glob.glob((sys.argv[2] if len(sys.argv) > 2 else D + "/ng_cache") + "/*.json"):
    try:
        a = json.load(open(f))
        if a.get("state") != -1 or a.get("h") is None or a.get("a") is None:
            continue
        kendi = lambda r: {r["home_id"], r["away_id"]} == {a["home_id"], a["away_id"]} and {r["h"], r["a"]} == {a["h"], a["a"]}
        G = [[x for x in (B._satir(r, t) for r in a.get(v, []) if not kendi(r)) if x][:12] for v, t in (("v1", a["home_id"]), ("v2", a["away_id"]))]
        if min(map(len, G)) < 6:
            continue
        r = V.run_value_hunting(G[0][:6], [m for m in G[0] if m["is_home"]][:6], G[1][:6], [m for m in G[1] if not m["is_home"]][:6])
        x, ko = a.get("xb") or {}, a.get("ko_x") or 0
        if x and ko and x.get("t", 0) > ko:
            x = {}                                       # maç başladıktan sonra alınmış oran sayılmaz
        M.append(dict(ko=ko, f=a["h"] - a["a"], t=a["h"] + a["a"], mf=r["spread"], mt=r["exp_total"], mp=r["prob_home"] / (r["prob_home"] + r["prob_away"]),
                      x=x, nah=a.get("ah_line"), nou=a.get("ou_line")))
    except Exception:
        continue
M.sort(key=lambda m: m["ko"]); orta = median(m["ko"] for m in M)
print(f"{len(M)} biten maç · 1xBet kaydı olan {sum(1 for m in M if m['x'])} · NowGoal toplam çizgisi olan {sum(1 for m in M if m['nou'])}")
net = lambda o, k: (o - 1) * .88 if k else -1
hata = lambda Y, i: mean(abs(y[i]) for y in Y)
KOVA = ((0, 3), (3, 6), (6, 10), (10, 15), (15, 999))


def tablo(ad, S):
    """S: (ko, model - piyasa farkı, model hatası, piyasa hatası, model tarafının oranı)
    farklar aynı ölçekte: + = model daha yüksek diyor. piyasa hatası = gerçek - piyasa"""
    print(f"\n== {ad} · {len(S)} maç")
    if len(S) < 30:
        print("  yetersiz"); return
    print(f"  ortalama yanılma: model {hata(S, 2):.1f} · piyasa {hata(S, 3):.1f} sayı · piyasa kayması {mean(y[3] for y in S):+.1f}")
    print("  ayrışma      maç  model tarafı  ort.ayrışma  gerçek kayma   vergili ROI (eski/yeni yarı)")
    for lo, hi in KOVA:
        Y = [y for y in S if lo <= abs(y[1]) < hi and y[3] != 0 and y[1] != 0]
        if not Y:
            continue
        k = lambda y: (y[3] > 0) == (y[1] > 0)
        R = [(y[0], net(y[4], k(y))) for y in Y if y[4]]
        e, n = [r for t, r in R if t < orta], [r for t, r in R if t >= orta]
        yz = lambda L: f"{100*mean(L):+.0f}%" if L else "-"
        # gerçek kayma: sonuç, piyasadan modelin yönüne ortalama kaç sayı kaydı
        print(f"  {f'{lo}-{hi}' if hi < 999 else f'{lo}+':>7} {len(Y):7}   %{100*mean(map(k, Y)):<4.0f}      {mean(abs(y[1]) for y in Y):8.1f}  {mean(y[3] * (1 if y[1] > 0 else -1) for y in Y):+10.1f}"
              + (f"         {yz([r for _, r in R])} ({yz(e)}/{yz(n)}) {len(R)} oranlı" if R else ""))


tablo("TOPLAM · 1xBet", [(m["ko"], m["mt"] - m["x"]["ou_line"], m["t"] - m["mt"], m["t"] - m["x"]["ou_line"], m["x"].get("ou_over") if m["mt"] > m["x"]["ou_line"] else m["x"].get("ou_under"))
                         for m in M if m["x"].get("ou_line") is not None])
tablo("HANDİKAP · 1xBet", [(m["ko"], m["mf"] + m["x"]["ah_line"], m["f"] - m["mf"], m["f"] + m["x"]["ah_line"], m["x"].get("ah_home") if m["mf"] > -m["x"]["ah_line"] else m["x"].get("ah_away"))
                           for m in M if m["x"].get("ah_line") is not None])
tablo("TOPLAM · NowGoal çizgisi", [(m["ko"], m["mt"] - m["nou"], m["t"] - m["mt"], m["t"] - m["nou"], None) for m in M if m["nou"]])
tablo("HANDİKAP · NowGoal çizgisi", [(m["ko"], m["mf"] + m["nah"], m["f"] - m["mf"], m["f"] + m["nah"], None) for m in M if m["nah"] is not None])

K = []
for m in M:
    o1, o2 = m["x"].get("odd_home"), m["x"].get("odd_away")
    if o1 and o2 and m["f"]:
        p = (1 / o1) / (1 / o1 + 1 / o2); ev = m["mp"] > p                    # modelin piyasaya göre fazla beğendiği taraf
        K.append((m["ko"], abs(m["mp"] - p), m["mp"] if ev else 1 - m["mp"], p if ev else 1 - p, (m["f"] > 0) == ev, o1 if ev else o2, (m["mp"] > .5) != (p > .5)))
print(f"\n== KAZANAN · 1xBet · {len(K)} maç (modelin piyasadan FAZLA şans verdiği taraf)")
if len(K) >= 30:
    print("  ayrışma     maç   model dedi  piyasa dedi  gerçekte    vergili ROI (eski/yeni yarı)")
    for lo, hi in ((0, .05), (.05, .1), (.1, .15), (.15, .25), (.25, 1)):
        Y = [k for k in K if lo <= k[1] < hi]
        if Y:
            r = lambda L: f"{100*mean(net(k[5], k[4]) for k in L):+.0f}%" if L else "-"
            print(f"  %{100*lo:.0f}-{100*hi:.0f}".ljust(11) + f"{len(Y):5}   %{100*mean(k[2] for k in Y):<9.0f} %{100*mean(k[3] for k in Y):<10.0f} %{100*mean(k[4] for k in Y):<9.0f} {r(Y)} ({r([k for k in Y if k[0] < orta])}/{r([k for k in Y if k[0] >= orta])})")
    Y = [k for k in K if k[6]]
    if Y:
        # favoriler farklıysa modelin favorisi = fazla beğendiği taraf
        print(f"  Favoriler FARKLI: {len(Y)} maç · modelin favorisi %{100*mean(k[4] for k in Y):.0f} · piyasanın favorisi %{100-100*mean(k[4] for k in Y):.0f} kazandı")
