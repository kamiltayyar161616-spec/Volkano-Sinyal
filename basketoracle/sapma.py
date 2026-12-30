"""SADECE OKUR. BasketOracle'ın fark/toplam sapması gerçekte kaç? python3 sapma.py /root/sofa-proxy
Biten maçlarda modelin tahmini (maçın kendisi geçmişten çıkarılır) ile gerçek skor karşılaştırılır."""
import glob, json, math, sys
D = sys.argv[1]; sys.path.insert(0, D)
import basketball_api as B, value_hunting_basket as V
X = []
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
        l = max((x for x in r["handicap_lines"] if 2 < x["p_home_cover"] < 98), key=lambda x: abs(x["p_home_cover"] - 50))
        lo, hi = -4, 4
        for _ in range(40):
            m = (lo + hi) / 2
            if .5 * (1 + math.erf(m / math.sqrt(2))) < l["p_home_cover"] / 100: lo = m
            else: hi = m
        X.append((a["h"] - a["a"] - r["spread"], (r["spread"] - l["line"]) / lo, a["h"] + a["a"] - r["exp_total"], r["std_total"], "NBA" in (a.get("lig") or ""),
                  r["prob_home"] > r["prob_away"], a["h"] > a["a"], max(r["prob_home"], r["prob_away"])))
    except Exception:
        continue
for ad, Y in (("bütün ligler", X), ("adında NBA geçen", [x for x in X if x[4]])):
    if len(Y) < 10:
        print(ad, len(Y), "maç, yetersiz"); continue
    k = lambda i: math.sqrt(sum(y[i] ** 2 for y in Y) / len(Y))
    print(f"{ad}: {len(Y)} maç · FARK sapması gerçek {k(0):.1f} / modelin kullandığı {k(1):.1f} · TOPLAM gerçek {k(2):.1f} / model {k(3):.1f} · "
          f"kazanan tuttu %{100*sum(y[5]==y[6] for y in Y)/len(Y):.0f} / modelin söylediği %{sum(y[7] for y in Y)/len(Y):.0f}")
