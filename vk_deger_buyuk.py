"""29.12 BÜYÜK VERİ TESTİ (SADECE OKUR): Volkano maç öncesi MS oranı, keskin büroların (Pinnacle vb.) adil ihtimalinden ne zaman yüksek?
Kaynak: nowgoal.db ng_match — volkano_json.odds [1,X,2] ve market_json.p AYNI ANDA kaydedilir (maça ≥5 dk kalana kadar güncellenir -> son kayıt ≈ kapanış).
değer = Volkano oranı × keskin ihtimal. Kazanç %12 vergiyle: 1 + 0.88 × (oran − 1).
Sağlamlık: veri zamana göre ikiye bölünür (ESKİ yarı / YENİ yarı). İkisinde de + olmayan hiçbir şey gerçek sayılmaz."""
import json, sqlite3
from collections import defaultdict
n = sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True)
R = []
ornek = None
for mid, ko, mk, vk, fh, fa, lig in n.execute("SELECT mid, kickoff_utc, market_json, volkano_json, ft_h, ft_a, league_vk FROM ng_match "
                                               "WHERE ft_h IS NOT NULL AND market_json IS NOT NULL AND volkano_json IS NOT NULL ORDER BY kickoff_utc"):
    try:
        m, v = json.loads(mk), json.loads(vk)
        p, o = m.get("p"), [float(x) for x in (v.get("odds") or [])]
    except Exception:
        continue
    if not p or len(p) != 3 or len(o) != 3 or min(o) <= 1 or m.get("src") not in ("keskin", "ortalama"):
        continue
    if ornek is None:
        ornek = (list((m.get("odds") or {}).keys())[:20])
    k = 0 if fh > fa else 1 if fh == fa else 2
    R.append((ko, m.get("src"), p, o, k, lig))
print(f"maç {len(R)} · keskin {sum(r[1]=='keskin' for r in R)} · ortalama {sum(r[1]=='ortalama' for r in R)} · odds alanları: {ornek}")
yarim = len(R) // 2
S = []
for i, (ko, src, p, o, k, lig) in enumerate(R):
    for j in (0, 1, 2):
        S.append({"yari": "eski" if i < yarim else "yeni", "src": src, "j": j, "o": o[j], "p": p[j], "v": o[j] * p[j], "ok": k == j, "lig": lig})


def roi(X):
    return 100 * sum((0.88 * (x["o"] - 1)) if x["ok"] else -1 for x in X) / len(X) if X else 0


def satir(ad, X):
    if len(X) < 30:
        return
    E = [x for x in X if x["yari"] == "eski"]; Y = [x for x in X if x["yari"] == "yeni"]
    w = sum(x["ok"] for x in X)
    isa = "✅" if E and Y and len(E) >= 30 and len(Y) >= 30 and roi(E) > 0 and roi(Y) > 0 else "  "
    print(f" {isa} {ad:34} {len(X):6} · tuttu %{100*w/len(X):4.1f} (bekl %{100*sum(x['p'] for x in X)/len(X):4.1f}) · ROI vergili {roi(X):+6.1f}% · eski {roi(E):+6.1f}% ({len(E)}) · yeni {roi(Y):+6.1f}% ({len(Y)})")


BV = ((0, .95), (.95, 1.0), (1.0, 1.03), (1.03, 1.06), (1.06, 1.10), (1.10, 1.20), (1.20, 9))
BO = ((1, 1.5), (1.5, 2.0), (2.0, 3.0), (3.0, 5.0), (5.0, 99))
for src in ("keskin", "ortalama"):
    for j, ad in ((0, "MS 1"), (2, "MS 2"), (1, "X (bilgi)")):
        print(f"\n===== {src} · {ad}")
        T = [x for x in S if x["src"] == src and x["j"] == j]
        for a, b in BV:
            satir(f"değer {a:.2f}-{b:.2f}", [x for x in T if a <= x["v"] < b])
print("\n===== keskin · 1/2 · değer ≥ 1.03 · oran bandına göre")
T = [x for x in S if x["src"] == "keskin" and x["j"] != 1 and x["v"] >= 1.03]
for a, b in BO:
    satir(f"oran {a}-{b}", [x for x in T if a <= x["o"] < b])
print("\n===== keskin · 1/2 · değer ≥ 1.03 · en çok maçlı 15 Volkano ligi")
L = defaultdict(list)
for x in T:
    L[x["lig"]].append(x)
for lig, X in sorted(L.items(), key=lambda z: -len(z[1]))[:15]:
    satir(f"{(lig or '?')[:32]}", X)
print("\n✅ = eski ve yeni yarının İKİSİNDE de vergiden sonra + (her yarıda ≥30 bahis)")
