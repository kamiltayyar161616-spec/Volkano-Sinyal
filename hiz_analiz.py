"""02.12 kullanıcı: Pinnacle (7M) · SBOBET (Goaloo) · iddaa — aynı maçta hangisi önce? SADECE OKUR (data/bingo/hiz.jsonl).
1) ortak maç sayıları  2) gol anı: her kaynak yeni skoru/değişimi kaç sn sonra gösteriyor  3) oran düşüşü: kim önce, iddaa kaç sn geride.
Kullanım: python3 hiz_analiz.py [saat=24]"""
import json, os, statistics as st, sys, time
from collections import defaultdict

import pin_canli as PCL

KOK = os.path.dirname(os.path.abspath(__file__))
YOL = os.path.join(KOK, "data", "bingo", "hiz.jsonl")
SAAT = float(sys.argv[1]) if len(sys.argv) > 1 else 24
ESIK, PENCERE, IZ = 0.03, 60, 0.02
AD = {"p": "Pinnacle", "s": "SBOBET", "i": "iddaa"}


def oku():
    sinir = time.time() - SAAT * 3600
    M = defaultdict(list)
    for s in open(YOL):
        try:
            r = json.loads(s)
        except Exception:
            continue
        if r["t"] >= sinir:
            M[r["x"]].append(r)
    return M


def secenekler(r):
    """{kaynak: {seçenek: oran}} — MS 1/X/2 ve mevcut skorun Üst +0.5'i (1xbet skoruna göre)"""
    g = sum(map(int, r["sk"].split("-")))
    out = {}
    p = r.get("p")
    if p and p.get("sk") == r["sk"]:
        d = {}
        if p.get("ms"):
            d.update({f"MS {k}": v for k, v in zip("1X2", p["ms"]) if v})
        if p.get("u") and p["u"][0]:
            d["Üst+0.5"] = p["u"][0]
        out["p"] = d
    s = r.get("s")
    if s and s.get("sk") == r["sk"]:
        d = {}
        if s.get("ms"):
            d.update({f"MS {k}": v for k, v in zip("1X2", s["ms"]) if v})
        if s.get("u") and s.get("a") and s.get("cz") is not None:
            try:
                lam = PCL._lam(s["cz"], g, s["u"], s["a"])
                d["Üst+0.5"] = round(PCL._ust_adil(g + 0.5, g, lam), 3)
            except Exception:
                pass
        out["s"] = d
    i = r.get("i")
    if i:
        d = {f"MS {k}": v for k, v in zip("1X2", i.get("ms") or []) if v}
        u = (i.get("au") or {}).get(f"{g + 0.5:g}")
        if u and u[0]:
            d["Üst+0.5"] = u[0]
        out["i"] = d
    return out


def main():
    if not os.path.exists(YOL):
        print("hiz.jsonl yok — kayıt henüz başlamadı"); return
    M = oku()
    print(f"=== HIZ ANALİZİ · son {SAAT:g} saat · {len(M)} maç · {sum(map(len, M.values()))} satır ===\n")
    # 1) ortaklık
    var = defaultdict(set)
    for x, L in M.items():
        for r in L:
            for k in "psi":
                if r.get(k):
                    var[x].add(k)
    say = lambda *k: sum(1 for v in var.values() if set(k) <= v)
    print("1) ORTAK MAÇ")
    print(f"   Pinnacle+SBOBET {say('p', 's')} · Pinnacle+iddaa {say('p', 'i')} · SBOBET+iddaa {say('s', 'i')} · üçü birden {say('p', 's', 'i')}\n")

    # 2) gol anı — referans: 1xbet skorunun değiştiği ilk satır
    print("2) GOL ANI — 1xbet skoru değişince her kaynak kaç sn sonra (eksi = 1xbet'ten önce)")
    G = defaultdict(list)
    for x, L in M.items():
        for j in range(1, len(L)):
            if L[j]["sk"] == L[j - 1]["sk"]:
                continue
            t0, eski, yeni = L[j]["t"], L[j - 1]["sk"], L[j]["sk"]
            son_ = {}
            for k in "ps":                      # bu kaynak yeni skoru ilk ne zaman gösterdi (±180 sn)
                ts = [r["t"] for r in L if r.get(k) and r[k].get("sk") == yeni and abs(r["t"] - t0) <= 180]
                if ts:
                    G[k].append(min(ts) - t0); son_[k] = min(ts) - t0
            tg = min([t0] + [t0 + v for v in (son_.get(k) for k in "ps") if v is not None])   # skoru ilk gösteren kaynağın anı
            go = sum(map(int, eski.split("-")))         # iddaa: eski skorun Üst +0.5'i kapandı / değişti
            once = [r for r in L if r.get("i") and tg - 180 <= r["t"] < tg]
            ref = ((once[-1]["i"].get("au") or {}).get(f"{go + 0.5:g}") or [None])[0] if once else None
            if ref:
                ts = [r["t"] for r in L if r.get("i") and tg <= r["t"] <= t0 + 180
                      and ((r["i"].get("au") or {}).get(f"{go + 0.5:g}") or [None])[0] != ref]
                if ts:
                    G["i"].append(min(ts) - t0)
    for k in "psi":
        v = G[k]
        if v:
            print(f"   {AD[k]:9} n={len(v):3} · medyan {st.median(v):+.0f} sn · en hızlı %25 {sorted(v)[len(v) // 4]:+.0f} · en yavaş %25 {sorted(v)[3 * len(v) // 4]:+.0f}")
        else:
            print(f"   {AD[k]:9} veri yok")
    print()

    # 3) oran düşüşü olayları
    E = defaultdict(list)          # (kaynak) -> [(x, seçenek, t, düşüş)]
    S = {}                         # (x, kaynak, seçenek) -> [(t, oran)]
    for x, L in M.items():
        for r in L:
            for k, d in secenekler(r).items():
                for sec, o in d.items():
                    S.setdefault((x, k, sec), []).append((r["t"], o, r["sk"]))
    for (x, k, sec), h in S.items():
        son = -1e9
        for j, (t, o, sk) in enumerate(h):
            pen = [v for tt, v, s2 in h[:j + 1] if t - tt <= PENCERE and s2 == sk]
            tepe = max(pen)
            if (tepe - o) / tepe >= ESIK and t - son > PENCERE:
                E[k].append((x, sec, t, (tepe - o) / tepe, sk)); son = t

    def tepki(x, k, sec, t0, sk):
        """kaynak k aynı seçenekte t0-60..t0+120 arasında ≥%2 düştüğü ilk an (önceki değere göre); yoksa None"""
        h = [(t, o) for t, o, s2 in S.get((x, k, sec), []) if s2 == sk]
        ref = [o for t, o in h if t0 - 90 <= t <= t0 - 60] or [o for t, o in h if t <= t0 - 30]
        if not ref:
            return None
        r0 = max(ref)
        for t, o in h:
            if t0 - 60 <= t <= t0 + 120 and (r0 - o) / r0 >= IZ:
                return t - t0
        return "yok"

    print("3) ORAN DÜŞÜŞÜ (%3+ / 60 sn, MS 1/X/2 ve Üst +0.5) — A düşünce B ne zaman (eksi = B önce düşmüştü)")
    for a in "ps":
        for b in "psi":
            if a == b:
                continue
            L = [tepki(x, b, sec, t, sk) for x, sec, t, d, sk in E[a]]
            L = [v for v in L if v is not None]
            if not L:
                print(f"   {AD[a]} düştü -> {AD[b]}: ortak veri yok"); continue
            say_ = [v for v in L if v != "yok"]
            once = sum(1 for v in say_ if v < 0)
            ms = f"medyan {st.median(say_):+.0f} sn · {AD[b]} önce {once}/{len(say_)}" if say_ else "hiç tepki yok"
            print(f"   {AD[a]:8} düştü ({len(L):3}) -> {AD[b]:8}: {ms} · 2 dk içinde düşmedi {len(L) - len(say_)}")
    print("\n   iddaa için okuma: + değer = Pinnacle/SBOBET düştükten sonra iddaa'nın eski oranda kaldığı süre (oynama penceresi).")


if __name__ == "__main__":
    main()
