"""'Bir gol daha' analizi — SADECE OKUR (gol2_kayit.jsonl + ucuz_bot.db skor). 1. gol anında Volkano'nun yeni skor+0.5 Üst oranıyla
oynasaydık: 2. gol geldi mi, isabet, ROI (vergi %12 kârdan). Oran: 30. sn'deki (yoksa ilk okunan) oran."""
import json, sqlite3, time
from collections import defaultdict
U = sqlite3.connect("file:/root/Volkano-Sinyal/data/ucuz_bot.db?mode=ro", uri=True)
son = {i: (g, t) for i, g, t in U.execute("SELECT iid, MAX(g1+g2), MAX(t) FROM skor GROUP BY iid")}
R = []
for x in open("/root/volkano-bot/gol2_kayit.jsonl"):
    j = json.loads(x)
    O = {b: o for b, o, *_ in j["oranlar"] if isinstance(o, (int, float))}
    od = O.get(30) or next(iter(O.values()), None)
    gel_once = any(o == "2. gol geldi" for _, o, *_ in j["oranlar"])
    s = son.get(j["iid"])
    if not s or time.time() - s[1] < 7200: continue
    tut = s[0] > j["cizgi"]
    R.append(dict(j, od=od, tut=tut, once=gel_once))
print(f"kayıt {len(R)} (biten maç)")
G = defaultdict(list)
for r in R:
    b = "<45'" if r["gol_dk"] < 45 else "45-60'" if r["gol_dk"] < 60 else "60-75'" if r["gol_dk"] < 75 else "75'+"
    for k in (b, "TÜMÜ"): G[k].append(r)
print(f"{'1. gol':<8}{'n':>4}{'2. gol':>8}{'oranlı':>8}{'ort oran':>9}{'ROI':>7}{'gereken':>9}")
for k in sorted(G):
    L = G[k]; T = [r for r in L if r["od"] and not r["once"]]
    p = sum(r["tut"] for r in L) / len(L)
    roi = sum(((r["od"] - 1) * .88 if r["tut"] else -1) for r in T) / len(T) if T else None
    print(f"{k:<8}{len(L):>4}{100*p:>7.0f}%{len(T):>8}{(sum(r['od'] for r in T)/len(T) if T else 0):>9.2f}{(f'{100*roi:+.0f}%' if roi is not None else '-'):>7}{1+(1/p-1)/.88 if p else 99:>9.2f}")
