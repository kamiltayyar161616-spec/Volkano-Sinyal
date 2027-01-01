"""Ucuz A/Ü sinyallerinde +1 gol (skor +0.5 Üst): sayfanın sınırı mı (1.08 / 1.17), botun sınırı mı? Volkano'nun gerçekten kaydedilmiş canlı oranlarıyla. SADECE OKUR."""
import os, sqlite3, time
from bisect import bisect_right
from collections import defaultdict
D = os.environ.get("KD", "/root/Volkano-Sinyal/data/"); ro = lambda p: sqlite3.connect(f"file:{D}{p}?mode=ro", uri=True, timeout=30); be = lambda p: 1 + (1 / p - 1) / .88 if p else 0
u = ro("ucuz_bot.db"); M, SK = defaultdict(list), defaultdict(list)
for t, i, dk, g1, g2, h, a, d, r in u.execute("SELECT t,iid,dk,g1,g2,h,a,idd_dus,r FROM iz WHERE sinyal LIKE 'Üst%'"): M[(i, g1, g2)].append((t, dk or 0, h, a, d or 0, 9 if r is None else r))
for i, t, g in u.execute("SELECT iid,t,g1+g2 FROM skor ORDER BY iid,t"): SK[i].append((t, g))
S = {}
for k, X in M.items():
    X.sort(); t0, dk = X[0][:2]; son = [x for x in X if x[2] is not None]; X = [x for x in X if x[0] - t0 <= 40]
    if len(X) < 2 or not son or dk > 75: continue
    h, a = son[0][2:4]; L = SK.get(k[0], []); j = bisect_right([z[0] for z in L], t0); gs = next((t - t0 for t, g in L[j:] if g > k[1] + k[2]), None); dus, dm = max(x[4] for x in X) > 0, min(x[5] for x in X)
    ad = ("güç 3+" if len(X) >= 3 else "güç 2") + (" düşüş var" if dus else " düşüş yok")
    if ad == "güç 2 düşüş yok": ad += " değer≥.25" if dm >= .25 else " (oynanmaz)"
    S[k] = (ad, dk, gs, h + a > k[1] + k[2], t0)
T = [s[4] for s in S.values()]; print(f"sinyal {len(S)} ({time.strftime('%d.%m', time.gmtime(min(T)))} - {time.strftime('%d.%m', time.gmtime(max(T)))})\n\n1) 1 GOL DAHA GELME ORANI (75. dakikaya kadar)\n{'grup':32}{'hepsi':>12}{'ilk 90 sn golü hariç':>24}{'başa baş':>10}")
G = sorted({s[0] for s in S.values()})
for g in G:
    for ad, lo, hi in ((g, 0, 99), ("   0-30", 0, 30.99), ("   31-45", 31, 45.99), ("   46-75", 46, 99)):
        X = [s for s in S.values() if s[0] == g and lo <= s[1] <= hi]; Z = [s for s in X if not (s[2] is not None and s[2] <= 90)]
        if X and Z: p, q = sum(s[3] for s in X) / len(X), sum(s[3] for s in Z) / len(Z); print(f"{ad:32}{f'%{100*p:.0f} ({len(X)})':>12}{f'%{100*q:.0f} ({len(Z)})':>24}{be(q):>10.2f}")
b = ro("bekle_vk.db"); O = defaultdict(list)
for i, g1, g2, of, o in b.execute("SELECT s.iid, s.g1, s.g2, o.ofs, o.u05 FROM o JOIN s ON s.key=o.key WHERE o.src='akis' AND s.kaynak='ucuz' ORDER BY o.ofs"): O[(i, g1, g2)].append((of, o))
K = [k for k in O if k in S and "oynanmaz" not in S[k][0]]; print(f"\n2) VOLKANO ORANI KAYITLI {len(K)} SİNYAL: oran sınıra İLK değdiğinde oynansa (ilk 15 dk, vergi dahil)\n{'sınır':>8}{'oynanan':>9}{'tuttu':>8}{'ort. oran':>11}{'kâr %':>8}{'0.50 € ile':>12}")
T3 = {"güç 2": ((31, 1.23), (46, 1.30), (61, 1.40), (76, 1.39)), "güç 3": ((31, 1.26), (46, 1.24), (76, 99))}; BOT = lambda s: next((l for x, l in T3[s[0][:5]] if s[1] < x), 99); SAY = lambda s: 1.08 if s[0] == "güç 2 düşüş var" else 1.17 if s[0].startswith("güç 2") else 1.17
def sina(ad, f, K_=K):
    R = []
    for k in K_:
        o = next((o for _, o in O[k] if o and o >= f(S[k])), None)
        if o: R.append((o, S[k][3]))
    if not R: print(f"{ad:>8}{0:>9}"); return
    r = [(o - 1) * .88 if w else -1 for o, w in R]; print(f"{ad:>8}{len(R):>9}{100 * sum(w for _, w in R) / len(R):>7.0f}%{sum(o for o, _ in R) / len(R):>11.2f}{100 * sum(r) / len(r):>+8.1f}{.5 * sum(r):>+10.2f} €")
for l in (1.01, 1.05, 1.08, 1.11, 1.14, 1.17, 1.20, 1.23, 1.26, 1.30): sina(f"{l:.2f}", lambda s, l=l: l)
sina("SAYFA", SAY); sina("BOT", BOT); print("\n   gruplara göre (önce sayfanın sınırı, sonra botun sınırı)")
for g in G:
    K2 = [k for k in K if S[k][0] == g]
    if K2: print(f"  {g}: {len(K2)} sinyal"); sina("SAYFA", SAY, K2); sina("BOT", BOT, K2)
