"""29.12 (SADECE OKUR): vk_deger_buyuk'ta Volkano'nun 'fazla ödediği' taraf beklenenden ÇOK az kazandı. İki açıklama:
 (a) veri hatası — NowGoal↔Volkano eşleşmesi ters (ev/dep yer değiştirmiş) ya da yanlış maç;
 (b) Volkano bir şey biliyor (kadro/sakatlık) ve keskin oran o an bayat.
Test: değer ≥ 1.06 olan satırlarda (1) Volkano oranları ters çevrilince değer 1'e yaklaşıyor mu (= ters eşleşme),
(2) Volkano'nun favorisi ile keskin favori aynı mı, (3) KARŞI tarafa (diğer taraf, X hariç) Volkano oranıyla oynansa vergili ROI."""
import json, sqlite3
n = sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True)
R = []
for mid, ko, h, a, mk, vk, fh, fa in n.execute("SELECT mid, kickoff_utc, home, away, market_json, volkano_json, ft_h, ft_a FROM ng_match "
                                               "WHERE ft_h IS NOT NULL AND market_json IS NOT NULL AND volkano_json IS NOT NULL ORDER BY kickoff_utc"):
    try:
        m, v = json.loads(mk), json.loads(vk); p, o = m["p"], [float(x) for x in v["odds"]]
    except Exception:
        continue
    if m.get("src") != "keskin" or len(p) != 3 or len(o) != 3 or min(o) <= 1:
        continue
    R.append((ko, h, a, p, o, 0 if fh > fa else 1 if fh == fa else 2, v.get("home") or v.get("ev"), v.get("away") or v.get("dep"), v))
print("maç", len(R), "· volkano_json alanları:", list(R[0][8].keys()) if R else None)
yarim = len(R) // 2


def roi(L):
    return 100 * sum((0.88 * (o - 1)) if ok else -1 for o, ok in L) / len(L) if L else 0


for esik in (1.03, 1.06, 1.10):
    X = []
    for i, (ko, h, a, p, o, k, vh, va, v) in enumerate(R):
        for j in (0, 2):
            if o[j] * p[j] >= esik:
                ters = o[2 - j] * p[j]                       # Volkano oranları ters çevrilse bu tarafın değeri
                X.append({"i": i, "j": j, "ters": ters, "ayni_fav": (o.index(min(o)) == p.index(max(p))), "k": k, "o": o, "p": p, "h": h, "a": a, "vh": vh, "va": va})
    if not X:
        continue
    yakin = sum(0.90 <= x["ters"] <= 1.10 for x in X)
    print(f"\n===== değer ≥ {esik} · {len(X)} satır")
    print(f"  ters çevrilince değer 0.90–1.10 (ters eşleşme şüphesi): %{100*yakin/len(X):.0f} · Volkano ile keskin aynı favori: %{100*sum(x['ayni_fav'] for x in X)/len(X):.0f}")
    K = [(x["o"][2 - x["j"]], x["k"] == 2 - x["j"], x["i"]) for x in X]
    E = [(o, ok) for o, ok, i in K if i < yarim]; Y = [(o, ok) for o, ok, i in K if i >= yarim]
    print(f"  KARŞI taraf Volkano oranıyla: {len(K)} · tuttu %{100*sum(z[1] for z in K)/len(K):.0f} · vergili ROI {roi([(o, ok) for o, ok, i in K]):+.1f}% · eski {roi(E):+.1f}% ({len(E)}) · yeni {roi(Y):+.1f}% ({len(Y)})")
    for x in X[:6]:
        print(f"    örnek: NG {x['h']} - {x['a']} | Volkano {x['vh']} - {x['va']} | Volkano 1/X/2 {x['o']} | keskin p {x['p']} | sonuç {'1X2'[x['k']]}")
