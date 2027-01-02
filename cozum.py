"""02.01: canlı bot golü kaçırdıysa ne oynasa kâr ederdi? Volkano'nun GERÇEK canlı akış oranlarıyla. SADECE OKUR.
A) gol zaten atılmışken: yeni çizgi (bir gol daha) o anki oranla   B) sinyalden sonra bekleyip +1 / +2 gol, oran en az X ise"""
import json, os, sqlite3, subprocess, sys, time
from collections import defaultdict
K = os.environ.get("K", "/root/Volkano-Sinyal"); D = K + "/data/"; G = os.environ.get("GS", "/root/volkano-bot/gol_sonrasi.jsonl"); sys.stdout.reconfigure(line_buffering=True)
ro = lambda p: sqlite3.connect(f"file:{D}{p}?mode=ro", uri=True, timeout=30); gun = lambda t: time.strftime("%d.%m", time.gmtime(t + 10800)); F = {}
for p, s in (("iddaa_yuzde.db", "SELECT iid, ev, dep FROM sonuc WHERE ev IS NOT NULL"), ("acilis.db", "SELECT iid, h, a FROM m WHERE h IS NOT NULL"), ("iddaa_sinyal.db", "SELECT iid, h, a FROM s WHERE h IS NOT NULL"), ("ucuz_bot.db", "SELECT DISTINCT iid, h, a FROM iz WHERE h IS NOT NULL")):
    try: F.update({int(i): h + a for i, h, a in ro(p).execute(s)})
    except (sqlite3.Error, TypeError, ValueError) as e: print("atlanan kaynak", p, e)
def yaz(ad, L):                                                                     # L: (t, oran, tuttu)
    L = sorted(L); n = len(L)
    if n < 5: print(f"  {ad:38}{n:>5} bahis, az"); return
    r = [(o - 1) * .88 if w else -1 for _, o, w in L]; h = n // 2; f = lambda x: 100 * sum(x) / len(x); m = f(r) / 100; sd = (sum((x - m) ** 2 for x in r) / n) ** .5
    print(f"  {ad:38}{n:>5} bahis · tuttu %{f([w for *_, w in L]):.0f} · ort. oran {sum(o for _, o, _ in L) / n:.2f} · kazanç {f(r):+.1f}% (±{196 * sd / n ** .5:.0f}) · eski {f(r[:h]):+.0f} / yeni {f(r[h:]):+.0f}")
R, acik = [], 0
for x in open(G, encoding="utf-8"):
    try: j = json.loads(x); o = float(j["ust"]); top = F.get(int(j["iid"]))
    except (ValueError, TypeError, KeyError): continue
    if top is None: acik += 1; continue
    k = str(j.get("kaynak") or ""); R.append((j["t"], o, top > j["yeni_cz"], "iddaa sinyal" if "iddaa" in k else "güç 3+" if any(f"güç {z}" in k for z in range(3, 20)) else "güç 2" if "güç 2" in k else "güç 1"))
print(f"### A) GOL ZATEN ATILMIŞKEN YENİ ÇİZGİYİ ALMAK ({gun(min(r[0] for r in R)) if R else '-'}'den beri, sonucu bekleyen {acik})")
T1 = 1798632000
for ad, Q in (("hepsi", R), ("yalnız 30.12 sonrası (gerçek akış)", [r for r in R if r[0] >= T1])):
    print(" ", ad); [yaz(g, [r[:3] for r in Q if g in ("toplam", r[3])]) for g in ("toplam", "iddaa sinyal", "güç 3+", "güç 2")]
    for a, b in ((1.0, 1.15), (1.15, 1.3), (1.3, 1.5), (1.5, 99)): yaz(f"oran {a:.2f} - {b:.2f}" if b < 9 else f"oran {a:.2f}+", [r[:3] for r in Q if a <= r[1] < b])
print("\n### B) SİNYALDEN SONRA BEKLEYİP ALMAK (gerçek akış oranı, oran sınıra ilk geldiği anda, 15 dk içinde)")
b = ro("bekle_vk.db"); S = {k: (q, i, t, g1 + g2, gc) for k, q, i, t, g1, g2, gc in b.execute("SELECT key,kaynak,iid,t,g1,g2,guc FROM s")}; O = defaultdict(list)
for k, of, a, c in b.execute("SELECT key,ofs,u05,u15 FROM o WHERE src='akis' ORDER BY ofs"): O[k].append((of, a, c))
for g, kos in (("iddaa sinyal", lambda s: s[0] != "ucuz"), ("güç 3+", lambda s: s[0] == "ucuz" and (s[4] or 0) >= 3), ("güç 2", lambda s: s[0] == "ucuz" and (s[4] or 0) == 2)):
    for j, ad, LIM in ((1, "+1 gol", (1.01, 1.10, 1.15, 1.20, 1.30)), (2, "+2 gol", (1.01, 1.30, 1.40, 1.50, 1.70))):
        print(f"  {g}, {ad}")
        for bas in (0, 120):
            for lim in LIM:
                L = []
                for k, X in O.items():
                    s = S.get(k); top = F.get(int(s[1])) if s and kos(s) else None
                    if top is None: continue
                    o = next((x[j] for x in X if x[0] >= bas and x[j] and x[j] >= lim), None)
                    if o: L.append((s[2], o, top > s[3] + j - .5))
                yaz(f"  {'hemen' if not bas else '2 dk sonra'}, oran ≥{lim:.2f}", L)
print("\n### C) GOLÜ İLK KİM GÖSTERİYOR"); z = subprocess.run([sys.executable, "hiz_olc.py", "rapor"], cwd=K, capture_output=True, text=True); print(z.stdout[:5000] or "okunamadı: " + z.stderr[-300:]); print("BİTTİ")
