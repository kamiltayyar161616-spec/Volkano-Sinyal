"""Botun atladığı sinyaller için başa baş + %10 sınırı (sadece okur). Yöntem YAMA39 ile aynı: ilk 90 sn'de gol gelen çıkarılır, p = sonra en az 2 gol."""
import os, sqlite3
from bisect import bisect_right
from collections import defaultdict
K = os.environ.get("KD", "/root/Volkano-Sinyal/data/"); G = defaultdict(list); B = ((31, "0-30"), (46, "31-45"), (61, "46-60"), (76, "61-75"))
def ekle(g, dk, gs, f):
    b = next((a for u, a in B if (dk or 0) < u), None)
    if b and not (gs is not None and gs <= 90): G[(g, b)].append(f >= 2)
s = sqlite3.connect(f"file:{K}iddaa_sinyal.db?mode=ro", uri=True)
for dk, g1, g2, h, a, gs in s.execute("SELECT dk,g1,g2,h,a,gol_sn FROM s WHERE tip='ana' AND h IS NOT NULL"): ekle("iddaa", dk, gs, h + a - g1 - g2)
u = sqlite3.connect(f"file:{K}ucuz_bot.db?mode=ro", uri=True); M, SK = defaultdict(list), defaultdict(list)
for t, iid, dk, g1, g2, h, a, d, r in u.execute("SELECT t,iid,dk,g1,g2,h,a,idd_dus,r FROM iz WHERE h IS NOT NULL AND sinyal LIKE 'Üst%'"): M[(iid, g1, g2)].append((t, dk or 0, h, a, d or 0, 9 if r is None else r))
for iid, t, g1, g2 in u.execute("SELECT iid,t,g1,g2 FROM skor ORDER BY iid,t"): SK[iid].append((t, g1 + g2))
for (iid, g1, g2), X in M.items():
    X.sort(); t0, dk, h, a = X[0][:4]; X = [x for x in X if x[0] - t0 <= 40]; n = len(X)   # bot 40 sn içinde gelenleri sayar
    if n < 2: continue
    L = SK.get(iid, []); i = bisect_right([z[0] for z in L], t0); gs = next((t - t0 for t, g in L[i:] if g > g1 + g2), None); f = h + a - g1 - g2
    if n >= 3: ekle("güç 3+", dk, gs, f); continue
    dus, dm = max(x[4] for x in X) > 0, min(x[5] for x in X); oy = dk < 70 if dus else dk < 45 and dm >= .25
    ekle("güç 2 hepsi", dk, gs, f); ekle("güç 2 oynanan" if oy else "güç 2 ATLANAN", dk, gs, f)
print(f"{'sinyal':14}{'dk':7}{'adet':>5}{'tuttu':>7}{'başabaş':>9}{'+%10':>7}")
for g in ("iddaa", "güç 2 hepsi", "güç 2 oynanan", "güç 2 ATLANAN", "güç 3+"):
    for _, b in B:
        x = G[(g, b)]; n, w = len(x), sum(x)
        if n: p = w / n; print(f"{g:14}{b:7}{n:5}{100*p:6.0f}%" + (f"{1+(1/p-1)/.88:9.2f}{1+(1.1/p-1)/.88:7.2f}" if w else "        -      -"))
