"""Basket sonuçlanan sinyal analizi (sadece okur): tür/güç/taraf/çeyrek/fark/duraklama kırılımı,
isabet + Volkano ROI (vergi %12 kârdan) — Volkano ana barem ve ±1/±2 barem ayrı ayrı; ANİ'de Volkano takip süresi."""
import json, sqlite3, sys
from collections import defaultdict
DB = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/data/basket.db"
c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
S = [dict(r) for r in c.execute("SELECT * FROM sinyal WHERE sonuc_t IS NOT NULL AND son_se IS NOT NULL ORDER BY t")]
_k = sum(1 for s in S if s.get("kesin") == 1)
print(f"skoru kesin (maç sonu detaydan teyitli) {_k} · teyitsiz {len(S) - _k} — teyitsizler analize ALINMAZ")
S = [s for s in S if s.get("kesin") == 1]
_n = defaultdict(int)
for s in S: _n[s["tip"] or "barem"] += 1
print(f"sonuçlanan sinyal {len(S)} · " + ", ".join(f"{k} {v}" for k, v in sorted(_n.items())))
def toplam(s):
    return {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}.get(s["pazar"] or 140)
def kazanc(top, L, taraf, od):
    if top is None or L is None or od is None or top == L: return None
    tut = top > L if taraf == "Üst" else top < L
    return (tut, (od - 1) * 0.88 if tut else -1.0)
R = []
for s in S:
    s["tip"] = s["tip"] or "barem"
    if s["pazar"] == 64: continue
    top = toplam(s)
    vk = json.loads(s["vk"] or "{}")
    taraf = s["taraf"] or ("Alt" if s["yon"] == "düşüş" else "Üst")
    k0 = kazanc(top, vk["+0"][0], taraf, vk["+0"][1]) if "+0" in vk else None
    alt = {d: kazanc(top, vk[d][0], taraf, vk[d][1]) for d in vk}
    iddaa = kazanc(top, s["cizgi"], taraf, s["oran"]) if s["tip"] == "ucuz" else None
    R.append(dict(s=s, top=top, taraf=taraf, vk0=k0, alt=alt, iddaa=iddaa, ceyrek=(s["dk"] or "?")[:2], dur="⏸" in (s["dk"] or "")))
def tablo(baslik, anahtar, alan="vk0"):
    G = defaultdict(list)
    for r in R:
        if r[alan] is None: continue
        k = anahtar(r)
        if k is not None: G[k].append(r[alan])
    if not G: return
    print(f"\n== {baslik} ({'Volkano ana barem' if alan=='vk0' else alan}) ==")
    print(f"{'grup':<28}{'n':>4}{'isabet':>8}{'ROI':>8}")
    for k in sorted(G, key=str):
        L = G[k]; n = len(L); w = sum(x[0] for x in L); roi = sum(x[1] for x in L) / n
        print(f"{str(k):<28}{n:>4}{100*w/n:>7.0f}%{100*roi:>7.0f}%")
tablo("TÜR", lambda r: r["s"]["tip"])
tablo("TÜR · GÜÇ", lambda r: (r["s"]["tip"], "3+" if r["s"]["guc"] >= 3 else r["s"]["guc"]))
tablo("TÜR · TARAF", lambda r: (r["s"]["tip"], r["taraf"]))
tablo("TÜR · ÇEYREK", lambda r: (r["s"]["tip"], r["ceyrek"]))
tablo("TÜR · DURAKLAMA (⏸ skor sabit)", lambda r: (r["s"]["tip"], "⏸" if r["dur"] else "oyun"))
tablo("ANİ · FARK (iddaa−Volkano çizgi)", lambda r: ("ani", "≥4" if abs(r["s"]["fark"] or 0) >= 4 else "2-4" if abs(r["s"]["fark"] or 0) >= 2 else "<2") if r["s"]["tip"] == "ani" and r["s"]["fark"] is not None else None)
tablo("ANİ · TURDA SAYI (0 = skor değişmeden)", lambda r: ("ani", "0" if not r["s"]["puan_pencere"] else "sayılı") if r["s"]["tip"] == "ani" else None)
tablo("UCUZ · iddaa'da oynasaydık", lambda r: ("ucuz", "3+" if r["s"]["guc"] >= 3 else r["s"]["guc"]), alan="iddaa")
print("\n== Volkano ±barem (aynı taraf) — hangi barem en kârlı ==")
G = defaultdict(list)
for r in R:
    for d, k in r["alt"].items():
        if k: G[(r["s"]["tip"], d)].append(k)
for k in sorted(G):
    L = G[k]; n = len(L)
    print(f"{str(k):<28}{n:>4}{100*sum(x[0] for x in L)/n:>7.0f}%{100*sum(x[1] for x in L)/n:>7.0f}%")
print("\n== ANİ · Volkano takip (çizgi hareketi, iddaa yönünde +) ==")
T = defaultdict(list)
for r in R:
    s = r["s"]
    if s["tip"] != "ani" or not s["takip"]: continue
    z = json.loads(s["takip"]); z0 = z.get("0"); sg = 1 if r["taraf"] == "Üst" else -1
    for sn in ("15", "30", "60", "120"):
        if z0 is not None and z.get(sn) is not None: T[sn].append(sg * (z[sn] - z0))
for sn in ("15", "30", "60", "120"):
    if T[sn]: print(f"{sn:>4} sn: n {len(T[sn])} · Volkano ortalama {sum(T[sn])/len(T[sn]):+.1f} sayı iddaa yönüne gitti · takip eden %{100*sum(1 for x in T[sn] if x >= 1)/len(T[sn]):.0f}")
print("\n== son 15 sonuç ==")
for r in R[-15:]:
    s = r["s"]; k = r["vk0"]
    print(f"{s['tip']:<5} {s['mac'][:30]:<30} {s['dk'] or '':<10} {r['taraf']} {s['cizgi']} güç{s['guc']} fark {s['fark']} → toplam {r['top']} {'✓' if k and k[0] else '✗' if k else '-'} @{s['oran']}")
