"""GÜÇ 3+ ÖNCESİ YAKLAŞMA — kafes tablosunu SADECE OKUR.
Her güç 3+ anı (aynı maç+skorda 3. farklı Üst çizgi sinyali) için kafesteki son 10 dk iddaa görüntülerinden:
her turda kaç Üst yarım çizginin değeri (iddaa Üst × Pinnacle ihtimali) ≤0.50 / ≤0.55 / ≤0.60 / ≤0.65 idi.
Soru: güç 3 TEK TURDA mı oluşuyor (önceden görülemez) yoksa çizgiler birer birer mi yaklaşıyor (erken uyarı mümkün)?"""
import json, sqlite3, statistics, sys, zlib
from collections import defaultdict
sys.path.insert(0, "/root/Volkano-Sinyal"); import ucuz_bot as U
HEDEF = int(sys.argv[1]) if len(sys.argv) > 1 else 3   # 2 = güç 2 anı (2. farklı çizgi), 3 = güç 3
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/ucuz_bot.db?mode=ro", uri=True)
# güç 3+ anları
G, T3 = defaultdict(list), {}
for t, iid, g1, g2, sn in c.execute("SELECT t, iid, g1, g2, sinyal FROM iz WHERE sinyal LIKE 'Üst%' ORDER BY t"):
    a = (iid, g1, g2)
    G[a].append((t, sn))
    if a not in T3 and len({x[1] for x in G[a]}) >= HEDEF:
        T3[a] = t
print(f"güç {HEDEF}+ anı:", len(T3))
ESIKLER = (0.50, 0.55, 0.60, 0.65)
sonuc, ornek = defaultdict(list), []
for iid, tk, z in c.execute("SELECT iid, t, z FROM kafes WHERE kaynak='ucuz' ORDER BY t"):
    try:
        S = json.loads(zlib.decompress(z))
    except Exception:
        continue
    for (i, g1, g2), t3 in T3.items():
        if i != iid or not (t3 - 30 <= tk <= t3 + 60):
            continue
        seg = [x for x in S if (x[2], x[3]) == (g1, g2) and x[0] <= t3 and len(x) >= 7 and x[6]]
        if len(seg) < 3:
            continue
        g, ilk = g1 + g2, {}
        seri = []
        for x in seg:
            P, lam = x[5] or {}, x[6]
            R = []
            for k, m in P.items():
                if not k.startswith("14|") or not m or m[0] != 1:
                    continue
                try:
                    L = float(k.split("|")[1]); u = float((m[1] or {}).get("Üst"))
                except (TypeError, ValueError, IndexError):
                    continue
                if L <= g or round(L * 2) % 2 == 0 or u <= 1:
                    continue
                R.append(u / U.PC._ust_adil(L, g, lam))
            n = {e: sum(r <= e for r in R) for e in ESIKLER}
            seri.append((x[0], n))
            for e in ESIKLER:
                if n[e] >= HEDEF and e not in ilk:
                    ilk[e] = t3 - x[0]
        for e in ESIKLER:
            sonuc[e].append(ilk.get(e))
        if len(ornek) < 8:
            ornek.append((iid, g1, g2, t3, [(t3 - t_, n_[0.50], n_[0.55], n_[0.60]) for t_, n_ in seri[-8:]]))
        break
N = len(sonuc[0.50])
print(f"kafeste incelenebilen güç {HEDEF}+ anı: {N}\n")
print(f"eşik    ≥{HEDEF} çizgi bu eşiğin altına güç-3'ten ÖNCE indi   ortanca kaç sn önce")
for e in ESIKLER:
    L = [x for x in sonuc[e] if x is not None]
    once = [x for x in L if x >= 20]   # en az bir tur (20 sn) önce
    print(f"≤{e:.2f}   {len(once):>3}/{N}  (%{100*len(once)/max(N,1):.0f})                              {statistics.median(once) if once else 0:.0f} sn")
print("\nörnek zaman çizgileri (güç-3'e kalan sn: ≤.50 / ≤.55 / ≤.60 çizgi sayısı):")
for iid, g1, g2, t3, s in ornek:
    print(f"  {iid} {g1}-{g2}: " + "  ".join(f"{d}s:{a}/{b}/{c_}" for d, a, b, c_ in s))
