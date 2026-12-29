"""30.12 kullanıcı (SADECE OKUR): ARB 🛡 Garanti kombine kuponları tekli oynansaydı? Kaynak: arb db gl (seçimler, Volkano maç önü oranı) + gk (kuponlar).
Aynı para: kupon 5 € -> seçim başına 5/n €. İade = para geri. Vergi: her kazanan bahsin net kârından %12 (Volkano)."""
import os, sqlite3, sys
from collections import defaultdict
sys.path.insert(0, "/root/Volkano-Sinyal")
if len(sys.argv) > 1: DB = sys.argv[1]
else:
    import arb_para; DB = arb_para.DB
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
G = [dict(zip(("mac", "ko", "kay", "pz", "sec", "cz", "vk", "kup", "son", "h", "a"), r)) for r in c.execute("SELECT mac, ko, kaynak, pazar, sec, cz, vk, kupon, sonuc, h, a FROM gl WHERE vk IS NOT NULL ORDER BY ko")]
K = c.execute("SELECT id, n, oran, tutar, durum, getiri FROM gk WHERE durum IN ('kazandı','kaybetti') ORDER BY id").fetchall()
kar = lambda g, v: 0 if g["son"] == "iade" else (g["vk"] - 1) * (1 - v) if g["son"] == "kazandı" else -1
P = defaultdict(list)
for g in G:
    if g["kup"]: P[g["kup"]].append(g)
T = [(k, P[k[0]]) for k in K if P[k[0]] and all(g["son"] for g in P[k[0]])]
print(f"kupon {c.execute('SELECT COUNT(*) FROM gk').fetchone()[0]} · bitmiş {len(K)} · bütün maçları sonuçlu {len(T)}\n")
if T:
    y = sum(k[3] for k, _ in T); kn = lambda v: sum((k[5] - k[3]) * (1 - v) if k[5] > k[3] else k[5] - k[3] for k, _ in T)
    tn = lambda v: sum(k[3] / len(L) * sum(kar(g, v) for g in L) for k, L in T)
    print(f"AYNI PARA ({y:.0f} €), AYNI MAÇLAR\n  {'':10}{'tuttu':>14}{'vergisiz':>18}{'%12 vergili':>18}")
    n = sum(len(L) for _, L in T); w = sum(g["son"] == "kazandı" for _, L in T for g in L); i = sum(g["son"] == "iade" for _, L in T for g in L)
    for ad, a, f in (("KOMBİNE", f"{sum(k[4]=='kazandı' for k, _ in T)}/{len(T)}", kn), ("TEKLİ", f"{w}/{n} +{i} iade", tn)):
        print(f"  {ad:10}{a:>14}" + "".join(f"{f'{f(v):+.2f} € ({100*f(v)/y:+.0f}%)':>18}" for v in (0, .12)))
    X = sorted(((k[5] - k[3]) for k, _ in T), reverse=True); print(f"  en iyi 3 kupon çıkarılırsa kombine (vergisiz): {sum(X[3:]):+.2f} €")
S = [g for g in G if g["son"]]; m = S[len(S) // 2]["ko"] if S else ""


def satir(ad, L):
    if not L: return
    r = lambda Q, v=.12: f"{100*sum(kar(g, v) for g in Q)/len(Q):+.0f}%" if Q else "-"
    B = [g for g in L if g["son"] != "iade"]; w = sum(g["son"] == "kazandı" for g in B)
    be = sum(1 / (1 + (g["vk"] - 1) * .88) for g in B) / len(B) if B else 0
    print(f"  {ad:22}{len(L):>5}{(100*w/len(B) if B else 0):>7.0f}%{100*be:>9.0f}%{sum(g['vk'] for g in L)/len(L):>8.2f}{r(L, 0):>10}{r(L):>9}   {r([g for g in L if g['ko'] < m])} / {r([g for g in L if g['ko'] >= m])}")


print(f"\nBÜTÜN SEÇİMLER TEKLİ (kupona girmeyenler dahil)\n  {'':22}{'bahis':>5}{'tuttu':>8}{'gereken':>10}{'oran':>8}{'vergisiz':>10}{'vergili':>9}   eski / yeni yarı")
satir("HEPSİ", S)
for ad, f in (("💰 10.000 €+", lambda g: g["kay"] == "💰"), ("🔄 Gel Gel", lambda g: g["kay"] != "💰"), ("Beraberlikte iade", lambda g: g["pz"] == "DNB"), ("Üst", lambda g: g["sec"] == "Üst"), ("Alt", lambda g: g["sec"] == "Alt")): satir(ad, [g for g in S if f(g)])
for ks, ka in (("💰", "💰"), ("🔄", "🔄")):
    for pz in ("DNB", "Üst", "Alt"): satir(f"{ka} {pz}", [g for g in S if (g["kay"] == ks) and (g["pz"] == pz or g["sec"] == pz)])
for a, b in ((1, 1.2), (1.2, 1.4), (1.4, 1.7), (1.7, 9)): satir(f"oran {a}-{b}", [g for g in S if a <= g["vk"] < b])
