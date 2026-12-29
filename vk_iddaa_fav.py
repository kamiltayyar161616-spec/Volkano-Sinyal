"""29.12 kullanıcı onayı (SADECE OKUR): Volkano bir tarafa keskin piyasadan DAHA ÇOK güveniyorsa o tarafı İDDAA'da (vergisiz) oynamak kâr ettirir mi?
Volkano güveni = Volkano marjsız ihtimal / keskin ihtimal − 1 (nowgoal.db, aynı anda kayıt, maça ≥5 dk kala son).
iddaa oranı: iddaa_yuzde.db maç başlamadan önceki SON MS oranı. Sadece 1 ve 2 (beraberlik yok). Zaman sırasına göre iki yarı."""
import json, sqlite3, sys
from datetime import datetime, timezone
sys.path.insert(0, "/root/Volkano-Sinyal")
import uzlasi_basket as UB
K = "/root/Volkano-Sinyal/data/"
y = sqlite3.connect(f"file:{K}iddaa_yuzde.db?mode=ro", uri=True)
MAC = {i: (ev, dep, ko) for i, ev, dep, ko in y.execute("SELECT iid, ev, dep, ko FROM mac")}
SON = {}
for iid, t, js in y.execute("SELECT iid, t, js FROM snap ORDER BY iid, t"):
    if iid in MAC and t < MAC[iid][2]:
        for _, (st, sov, o) in json.loads(js).items():
            if st == 1:
                d = {str(n).strip(): odd for n, odd, pct in o.values() if odd}
                if all(d.get(k) for k in ("1", "0", "2")):
                    SON[iid] = (float(d["1"]), float(d["0"]), float(d["2"]))
n = sqlite3.connect(f"file:{K}nowgoal.db?mode=ro", uri=True)
NG = []
for h, a, ko, mk, vk, fh, fa in n.execute("SELECT home, away, kickoff_utc, market_json, volkano_json, ft_h, ft_a FROM ng_match "
                                          "WHERE ft_h IS NOT NULL AND market_json IS NOT NULL AND volkano_json IS NOT NULL AND kickoff_utc > '2026-12-20'"):
    try:
        m, v = json.loads(mk), json.loads(vk)
        if m.get("src") != "keskin":
            continue
        k = datetime.fromisoformat(str(ko).replace("Z", "+00:00")); k = k if k.tzinfo else k.replace(tzinfo=timezone.utc)
        o = [float(x) for x in v["odds"]]; inv = [1 / x for x in o]
        NG.append((h, a, (k.timestamp(), m["p"], [x / sum(inv) for x in inv], fh, fa)))
    except Exception:
        continue
R = []
for iid, od in SON.items():
    ev, dep, ko = MAC[iid]
    x = UB._bul(ev, dep, [z for z in NG if abs(z[2][0] - ko) < 3 * 3600])
    if not x:
        continue
    t, ps, pv, fh, fa = x
    kaz = 0 if fh > fa else 1 if fh == fa else 2
    for j in (0, 2):
        R.append({"t": t, "j": j, "guven": pv[j] / ps[j] - 1, "idd": od[j], "ok": kaz == j, "fav": ps[j] == max(ps), "ps": ps[j]})
R.sort(key=lambda r: r["t"]); yari = R[len(R) // 2]["t"] if R else 0
print(f"iddaa maç öncesi oranlı {len(SON)} · eşleşen maç {len(R)//2}\n")


def satir(ad, X):
    if not X:
        print(f"  {ad:42} yok"); return
    f = lambda L: 100 * sum((r["idd"] - 1) if r["ok"] else -1 for r in L) / len(L) if L else 0
    E = [r for r in X if r["t"] < yari]; Y = [r for r in X if r["t"] >= yari]
    w = sum(r["ok"] for r in X)
    print(f"  {ad:42} {len(X):4} · tuttu %{100*w/len(X):3.0f} (keskin bekl %{100*sum(r['ps'] for r in X)/len(X):3.0f}) · ort.iddaa {sum(r['idd'] for r in X)/len(X):.2f}"
          f" · ROI {f(X):+6.1f}% · eski {f(E):+6.1f}% ({len(E)}) · yeni {f(Y):+6.1f}% ({len(Y)})")


print("== kontrol")
satir("tüm 1/2 seçenekleri", R)
satir("tüm keskin favoriler", [r for r in R if r["fav"]])
print("\n== Volkano keskinden DAHA ÇOK güveniyor -> o taraf iddaa'da")
for e in (0.03, 0.05, 0.10, 0.15, 0.20):
    satir(f"güven ≥ +%{100*e:.0f}", [r for r in R if r["guven"] >= e])
    satir(f"   …sadece favoriyse", [r for r in R if r["guven"] >= e and r["fav"]])
print("\n== Volkano DAHA AZ güveniyor (ters) -> o taraf iddaa'da")
for e in (0.05, 0.10, 0.20):
    satir(f"güven ≤ −%{100*e:.0f}", [r for r in R if r["guven"] <= -e])
