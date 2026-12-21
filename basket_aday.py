"""Basket: 25-60 sn duruş ADAYLARI vs 60+ sn UCUZ ALT sinyalleri (22.12 kullanıcı: "60 sn fazla değil mi"). SADECE OKUR.
Aynı dönem (ilk aday kaydından beri), (maç, pazar, çeyrek) başına ilk kayıt. Volkano gerçek (taze) oran: +0 ve +3 barem. ROI vergi %12 kârdan."""
import json, sqlite3
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
A = [dict(r) for r in c.execute("SELECT * FROM aday ORDER BY t")]
if not A:
    raise SystemExit("henüz aday yok")
t0 = A[0]["t"]
S = [dict(r) for r in c.execute("SELECT * FROM sinyal WHERE tip='ucuz' AND taraf='Alt' AND pazar!=64 AND t>=? ORDER BY t", (t0,))]
for s in S:
    s["ceyrek"] = int((s["dk"] or "Ç0")[1:2] or 0) if (s["dk"] or "").startswith("Ç") else 0
    s["sabit"] = int(s["dk"].split("⏸")[1].replace("sn", "")) if "⏸" in (s["dk"] or "") else 60


def grup(L, ad):
    gor, R = set(), {"+0": [], "+3": []}
    oyn = bek = 0
    for s in L:
        a = (s["iid"], s["pazar"], s["ceyrek"])
        if a in gor or s.get("kesin") not in (1, 2) or s.get("son_se") is None:
            bek += s.get("kesin") not in (1, 2)
            continue
        gor.add(a)
        top = {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}[s["pazar"]]
        z = json.loads(s["vk_taze"] or "{}")
        for k in ("+0", "+3"):
            v = z.get(k)
            if not isinstance(v, list) or top == v[0]:
                continue
            tut = top < v[0]
            R[k].append((tut, (v[1] - 1) * .88 if tut else -1, v[1]))
            if k == "+3" and v[1] >= 1.50:
                oyn += 1
    print(f"\n{ad}  (sonuçlanan {len(gor)}, bekleyen {bek}, +3 baremde Volkano ≥1.50: {oyn})")
    for k, X in R.items():
        if X:
            print(f"  {k}: n {len(X):>3} · isabet {100*sum(x[0] for x in X)/len(X):>3.0f}% · ROI {100*sum(x[1] for x in X)/len(X):>+4.0f}% · ort.oran {sum(x[2] for x in X)/len(X):.2f}")
    X = [x for x in R["+3"] if x[2] >= 1.50]
    if X:
        print(f"  +3 ve oran ≥1.50 (botun oynayacakları): n {len(X)} · isabet {100*sum(x[0] for x in X)/len(X):.0f}% · ROI {100*sum(x[1] for x in X)/len(X):+.0f}%")


for s in A:
    s["sonra60"] = any(x["iid"] == s["iid"] and x["se"] == s["se"] and x["sd"] == s["sd"] for x in S)
print(f"Aday: {len(A)} · aynı duruşta 60 sn sinyali de gelen: {sum(s['sonra60'] for s in A)} · gelmeyen (60 sn'ye varmadan oyun başlamış): {sum(not s['sonra60'] for s in A)}")
grup(A, "ADAY 25-60 sn (tümü)")
grup([s for s in A if not s["sonra60"]], "ADAY 25-60 sn — 60 sn sinyali GELMEYENLER (şu an kaçırdıklarımız)")
grup([s for s in A if s["sonra60"]], "ADAY 25-60 sn — 60 sn sinyali de gelenler (erken girseydik)")
grup(S, "SİNYAL 60+ sn (mevcut kural)")
