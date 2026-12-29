"""30.12 (SADECE OKUR) arb_x devamı: snap siliniyor -> kalıcı 'sinyal' tablosu (1x2, para payı − ihtimal ≥ 25 puan, 1 ya da 2'ye yığılma, maç öncesi).
beklenen beraberlik = nowgoal keskin/uzlaşı X ihtimali (aynı maç); X oranı = Volkano. Yığılan para = pay × hacim (sinyal anı)."""
import json, sqlite3, sys
from datetime import datetime, timezone
sys.path.insert(0, "/root/Volkano-Sinyal")
import arb_para as A, uzlasi_basket as UB
c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True)
SO = {m: (h, a) for m, h, a in c.execute("SELECT mid, h, a FROM sonuc WHERE h IS NOT NULL")}
D55 = {m for (m,) in c.execute("SELECT mid FROM gl WHERE pazar='DNB' AND vk IS NOT NULL AND sonuc IS NOT NULL")}
N = {}
for h, a, ko, mk, vj in sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True).execute("SELECT home, away, kickoff_utc, market_json, volkano_json FROM ng_match WHERE market_json IS NOT NULL AND kickoff_utc > '2026-12-05'"):
    try:
        k = datetime.fromisoformat(str(ko).replace("Z", "+00:00")); k = k if k.tzinfo else k.replace(tzinfo=timezone.utc)
        p = json.loads(mk)["p"]; v = json.loads(vj) if vj else {}; x = (p[1], float(v["odds"][1]) if v.get("odds") else None)
        for e, d in {(h or "", a or ""), (v.get("home") or "", v.get("away") or "")}:
            if e and d: N.setdefault(int(k.timestamp() // 3600), []).append((e, d, x))
    except Exception: pass
R, g, yok = [], set(), 0
for mid, sec, ko, ev, dep, pay, hac, h, a in c.execute("SELECT mid, sec, ko, ev, dep, pay, hacim, h, a FROM sinyal WHERE pazar='1x2' AND canli=0 ORDER BY ko, pay DESC"):
    if str(sec) not in ("1", "2") or mid in g: continue
    if h is None: h, a = SO.get(mid, (None, None))
    k = A._ko(ko)
    if h is None or not k: continue
    g.add(mid); t = k.timestamp(); H = int(t // 3600)
    x = UB._bul(A._arb_ad(ev), A._arb_ad(dep), N.get(H, []) + N.get(H - 1, []) + N.get(H + 1, []))
    if not x: yok += 1
    R.append({"m": mid, "t": t, "x": h == a, "p": x[0] if x else None, "v": x[1] if x else None, "e": (pay or 0) * (hac or 0), "w": (h > a) == (str(sec) == "1") and h != a})
m = R[len(R) // 2]["t"] if R else 0
print(f"1x2 yığılma sinyali, sonuçlu maç {len(R)} · oranı bulunamayan {yok} · DNB'deki 55'ten burada {sum(r['m'] in D55 for r in R)}\n")
print(f"{'':34}{'maç':>5}{'berabere':>9}{'beklenen':>9}{'z':>6} | {'taraf kazandı':>13} | {'X Volkano vergili':>18}   eski / yeni")


def satir(ad, Q):
    Q = [r for r in Q if r["p"]]
    if len(Q) < 15: print(f"{ad:34}{len(Q):>5}  az"); return
    n = len(Q); e = sum(r["p"] for r in Q); s = sum(r["p"] * (1 - r["p"]) for r in Q) ** .5; b = sum(r["x"] for r in Q); V = [r for r in Q if r["v"]]
    f = lambda L: f"{100*sum((r['v'] - 1) * .88 if r['x'] else -1 for r in L)/len(L):+.0f}%" if L else "-"
    print(f"{ad:34}{n:>5}{100*b/n:>8.0f}%{100*e/n:>8.0f}%{(b-e)/s:>+6.1f} | {100*sum(r['w'] for r in Q)/n:>12.0f}% | {f(V):>7} ({len(V)} maç)   {f([r for r in V if r['t'] < m])} / {f([r for r in V if r['t'] >= m])}")


satir("HEPSİ", R); satir("DNB'deki maçlar", [r for r in R if r["m"] in D55]); B = [r for r in R if r["m"] not in D55]
print("\n-- o 55 maç HARİÇ --"); satir("HEPSİ (karar satırı 1)", B); satir("yığılan para ≥10.000 € (karar 2)", [r for r in B if r["e"] >= 10000])
for a, b in ((0, 1000), (1000, 3000), (3000, 10000), (10000, 50000), (50000, 1e12)): satir(f"  {a//1000}-{'∞' if b > 1e9 else int(b/1000)} bin €", [r for r in B if a <= r["e"] < b])
