"""Maç önü Alt 0.75-0.80 bulgusunu doğrula — SADECE OKUR. Her (maç, pazar) için maça 30-5 dk kala SON kayıt, değer aralığındaki EN ucuz Alt baremi.
Maç maç liste + tekil maç sayısıyla isabet/ROI (aynı maçın birden çok baremi/diliminin şişirmesi yok). Volkano oranı aynı barem. Vergi %12.
Kullanım: python3 on_dogrula.py [alt=0.75] [ust=0.80] [taraf=Alt]"""
import json, sqlite3, sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import basket_bot as B
A_ = float(sys.argv[1]) if len(sys.argv) > 1 else 0.75
U_ = float(sys.argv[2]) if len(sys.argv) > 2 else 0.80
TR_ = sys.argv[3] if len(sys.argv) > 3 else "Alt"
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True)
son = {i: (se, sd) for i, se, sd in c.execute("SELECT iid, se, sd FROM olay WHERE bitti=1")}
SON = {}
for iid, t, ko, mac, lig, idd, vk in c.execute("SELECT iid, t, ko, mac, lig, idd, vk FROM on_kayit WHERE ko - t BETWEEN 300 AND 1800 ORDER BY t"):
    SON[iid] = (ko, mac, lig, idd, vk)
R = []
for iid, (ko, mac, lig, idd, vk) in SON.items():
    if iid not in son:
        continue
    se, sd = son[iid]
    P = json.loads(idd)
    VKM = {k: {float(L): tuple(x) for L, x in z.items()} for k, z in json.loads(vk).items()}
    for st, L_ in P.items():
        k = {"114": "t", "619": "1", "620": "2"}[st]
        mer = VKM.get(k)
        top = {"114": se + sd, "619": se, "620": sd}[st]
        best = None
        for L, a, u in L_:
            pu = B.p_ust(mer, L)
            if pu is None:
                continue
            od, dv = (a, a * (1 - pu)) if TR_ == "Alt" else (u, u * pu)
            v = (mer.get(L) or (None, None))[0 if TR_ == "Alt" else 1]
            if A_ <= dv < U_ and v and top != L and (best is None or dv < best[0]):
                best = (dv, L, od, v)
        if best:
            dv, L, od, v = best
            tut = top < L if TR_ == "Alt" else top > L
            R.append((iid, mac, lig, {"114": "maç", "619": "ev", "620": "dep"}[st], L, od, v, dv, top, tut, (v - 1) * .88 if tut else -1))
R.sort(key=lambda x: SON[x[0]][0])
for r in R:
    print(f"{r[1][:30]:<30} {r[2][:14]:<14} {r[3]:<3} {TR_} {r[4]} iddaa {r[5]} VK {r[6]} değer {r[7]:.3f} | son {r[8]} {'✅' if r[9] else '❌'}")
n = len(R)
if n:
    print(f"\n{TR_} {A_}-{U_}: {n} kayıt · {len({r[0] for r in R})} tekil maç · isabet {100*sum(r[9] for r in R)/n:.0f}% · ROI {100*sum(r[10] for r in R)/n:+.0f}% · ort VK oran {sum(r[6] for r in R)/n:.2f}")
    for pz in ("maç", "ev", "dep"):
        X = [r for r in R if r[3] == pz]
        if X:
            print(f"  {pz}: n {len(X)} · isabet {100*sum(r[9] for r in X)/len(X):.0f}% · ROI {100*sum(r[10] for r in X)/len(X):+.0f}%")
    M = {}
    for r in R:
        M.setdefault(r[0], []).append(r)
    ilk = [v[0] for v in M.values()]
    print(f"  maç başına 1 kayıt: n {len(ilk)} · isabet {100*sum(r[9] for r in ilk)/len(ilk):.0f}% · ROI {100*sum(r[10] for r in ilk)/len(ilk):+.0f}%")
