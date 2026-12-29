"""Maç öncesi futbol uzlaşı GERİYE DÖNÜK TEST (SADECE OKUR).
iddaa: iddaa_yuzde.db — maç başlamadan önceki SON kayıttaki MS (1/0/2) oranları, marjsız.
Uzlaşı: nowgoal.db ng_match.market_json "p" (keskin bürolar ya da bürolar ortalaması), sonuç ft_h/ft_a.
Eşleşme: takım adları (uzlasi_basket._bul) + başlama ±3 saat.
fark = iddaa ihtimali / uzlaşı ihtimali − 1:  + = iddaa o seçeneği piyasadan fazla kısmış ("iddaa biliyor")
                                             − = iddaa o seçeneğe piyasadan yüksek oran veriyor (iddaa'da değer)"""
import json, os, sqlite3, sys
from datetime import datetime, timezone
sys.path.insert(0, "/root/Volkano-Sinyal")
import uzlasi_basket as UB

K = "/root/Volkano-Sinyal/data/"
y = sqlite3.connect(f"file:{K}iddaa_yuzde.db?mode=ro", uri=True)
MAC = {i: (ev, dep, ko) for i, ev, dep, ko in y.execute("SELECT iid, ev, dep, ko FROM mac")}
SON = {}
for iid, t, js in y.execute("SELECT iid, t, js FROM snap ORDER BY iid, t"):
    if iid in MAC and t < MAC[iid][2]:
        for mid, (st, sov, o) in json.loads(js).items():
            if st == 1:
                d = {str(n).strip(): odd for n, odd, pct in o.values() if odd}
                if all(d.get(k) for k in ("1", "0", "2")):
                    SON[iid] = (t, (float(d["1"]), float(d["0"]), float(d["2"])))
print(f"iddaa maç {len(MAC)} · maç öncesi MS oranı olan {len(SON)}")

n = sqlite3.connect(f"file:{K}nowgoal.db?mode=ro", uri=True)
NG = []
for mid, h, a, ko, mk, fh, fa in n.execute("SELECT mid, home, away, kickoff_utc, market_json, ft_h, ft_a FROM ng_match WHERE market_json IS NOT NULL AND ft_h IS NOT NULL"):
    try:
        k = datetime.fromisoformat(str(ko).replace("Z", "+00:00"))
        if k.tzinfo is None:
            k = k.replace(tzinfo=timezone.utc)
        p = json.loads(mk).get("p")
        if p and len(p) == 3:
            NG.append((h, a, (k.timestamp(), p, fh, fa, json.loads(mk).get("src"))))
    except Exception:
        continue
print(f"NowGoal sonuçlu + uzlaşılı maç {len(NG)}")

R = []
for iid, (t, od) in SON.items():
    ev, dep, ko = MAC[iid]
    aday = [(h, a, x) for h, a, x in NG if abs(x[0] - ko) < 3 * 3600]
    x = UB._bul(ev, dep, aday)
    if not x:
        continue
    _, pu, fh, fa, src = x
    inv = [1 / o for o in od]; pi = [v / sum(inv) for v in inv]
    kaz = 0 if fh > fa else 1 if fh == fa else 2
    for j, ad in enumerate(("1", "X", "2")):
        if pu[j] > 0:
            R.append({"sec": ad, "oran": od[j], "pi": pi[j], "pu": pu[j], "fark": pi[j] / pu[j] - 1, "ok": kaz == j, "src": src})
print(f"eşleşen maç {len(R) // 3} · seçenek {len(R)}\n")


def satir(ad, X):
    if not X:
        print(f"  {ad:44} yok"); return
    w = sum(r["ok"] for r in X); roi = sum((r["oran"] - 1) if r["ok"] else -1 for r in X)
    print(f"  {ad:44} {len(X):4} · tuttu %{100*w/len(X):4.1f} · uzlaşı bekl. %{100*sum(r['pu'] for r in X)/len(X):4.1f} · iddaa bekl. %{100*sum(r['pi'] for r in X)/len(X):4.1f} · ort.oran {sum(r['oran'] for r in X)/len(X):4.2f} · iddaa ROI {100*roi/len(X):+6.1f}%")


print("== iddaa KISMIŞ (iddaa ihtimali > uzlaşı) — 'iddaa biliyor' mu?")
for a, b in ((.05, .10), (.10, .20), (.20, .40), (.40, 9)):
    satir(f"fark +%{100*a:.0f}…+%{100*b:.0f}", [r for r in R if a <= r["fark"] < b])
print("\n== iddaa YÜKSEK ORAN veriyor (iddaa ihtimali < uzlaşı) — iddaa'da değer var mı?")
for a, b in ((-.10, -.05), (-.20, -.10), (-.40, -.20), (-9, -.40)):
    satir(f"fark %{100*a:.0f}…%{100*b:.0f}", [r for r in R if a <= r["fark"] < b])
print("\n== seçeneğe göre, iddaa kısmış %10+")
for s in "1X2":
    satir(f"{s}", [r for r in R if r["sec"] == s and r["fark"] >= .10])
print("\n== seçeneğe göre, iddaa yüksek oran %10+")
for s in "1X2":
    satir(f"{s}", [r for r in R if r["sec"] == s and r["fark"] <= -.10])
print("\n(ROI iddaa'nın maç öncesi son oranıyla, vergisiz. 'tuttu' uzlaşı beklentisinden belirgin yüksekse sinyal var demektir)")
