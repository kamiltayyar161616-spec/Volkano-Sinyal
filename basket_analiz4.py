"""Basket UCUZ · DEĞER ARALIĞI analizi — SADECE OKUR. (futbol 3+ sinyalinde yaptığımız gibi)
Değer = iddaa oranı × Volkano adil ihtimali (iddaa normali ~0.78; sinyal ≤0.66). Hangi aralık, hangi çeyrek/duruş, hangi güç kazanıyor?
Her (maç, taraf, çeyrek, aralık) için İLK sinyal · ROI Volkano aynı barem oranıyla, vergi %12 kârdan."""
import json, re, sqlite3, sys
from collections import defaultdict
TAZE = "snapshot" not in sys.argv
DB = next((a for a in sys.argv[1:] if a.endswith(".db")), "/root/Volkano-Sinyal/data/basket.db")
print("oran kaynağı:", "TAZE (maç sayfası, gerçek)" if TAZE else "SNAPSHOT (şişik, eski)")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True); c.row_factory = sqlite3.Row
S = [dict(r) for r in c.execute("SELECT * FROM sinyal WHERE sonuc_t IS NOT NULL AND son_se IS NOT NULL AND kesin IN (1,2) AND tip='ucuz' AND deger IS NOT NULL ORDER BY t")]
def sonuc(s):
    vk = json.loads((s.get("vk_taze") if TAZE else s["vk"]) or "{}")       # 21.12: varsayılan GERÇEK (taze) Volkano oranı; "snapshot" argümanı eski şişik oranlar
    if "+0" not in vk or s["pazar"] == 64: return None
    L, od = vk["+0"]; t = {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}.get(s["pazar"] or 140)
    if t is None or t == L: return None
    tut = t > L if s["taraf"] == "Üst" else t < L
    return tut, ((od - 1) * 0.88 if tut else -1.0), od
def aralik(d):
    return "a ≤0.50" if d <= .50 else "b 0.50-0.55" if d <= .55 else "c 0.55-0.60" if d <= .60 else "d 0.60-0.63" if d <= .63 else "e 0.63-0.66"
def durus(dk):
    m = re.search(r"⏸(\d+)", dk or ""); x = int(m.group(1)) if m else 0
    return "oyun" if not m else "mola" if x < 100 else "arasi" if x < 300 else "devre"
R, gor = [], set()
for s in S:
    k = sonuc(s)
    if not k: continue
    q, d, a = (s["dk"] or "?")[:2], durus(s["dk"]), aralik(s["deger"])
    key = (s["iid"], s["taraf"], q, a)
    if key in gor: continue
    gor.add(key)
    R.append(dict(s=s, k=k, q=q, d=d, a=a, c34=q in ("Ç3", "Ç4"), guc="2+" if (s["guc"] or 1) >= 2 else "1"))
print(f"ucuz sinyal {len(S)} · tekil {len(R)} · maç {len({r['s']['iid'] for r in R})}")
def tablo(baslik, filtre, anahtar):
    G = defaultdict(list)
    for r in R:
        if filtre(r): G[anahtar(r)].append(r["k"])
    print(f"\n== {baslik} ==\n{'grup':<34}{'n':>4}{'isabet':>8}{'ROI':>7}{'ort.oran':>9}")
    for k in sorted(G, key=str):
        L = G[k]; w = sum(x[0] for x in L)
        print(f"{str(k):<34}{len(L):>4}{100*w/len(L):>7.0f}%{100*sum(x[1] for x in L)/len(L):>6.0f}%{sum(x[2] for x in L)/len(L):>9.2f}")
tablo("DEĞER ARALIĞI · tümü", lambda r: True, lambda r: r["a"])
tablo("DEĞER ARALIĞI · Ç3+Ç4 mola/arası (botun oynadığı)", lambda r: r["c34"] and r["d"] in ("mola", "arasi"), lambda r: r["a"])
tablo("DEĞER × TARAF · Ç3+Ç4 mola/arası", lambda r: r["c34"] and r["d"] in ("mola", "arasi"), lambda r: (r["s"]["taraf"], r["a"]))
tablo("DEĞER × ÇEYREK GRUBU", lambda r: True, lambda r: ("Ç3-4" if r["c34"] else "Ç1-2", r["a"]))
tablo("GÜÇ (aynı anda ucuzlayan pazar) · Ç3+Ç4 mola/arası", lambda r: r["c34"] and r["d"] in ("mola", "arasi"), lambda r: (r["guc"], r["s"]["taraf"]))
tablo("PAZAR · Ç3+Ç4 mola/arası", lambda r: r["c34"] and r["d"] in ("mola", "arasi"), lambda r: ({140: "maç", 615: "ev", 616: "dep"}.get(r["s"]["pazar"]), r["s"]["taraf"]))

def ob(o): return "a <1.60" if o < 1.60 else "b 1.60-1.75" if o < 1.75 else "c 1.75-2.00" if o < 2.0 else "d 2.00-2.50" if o < 2.5 else "e 2.50+"
tablo("VOLKANO ORANI · Ç3+Ç4 mola/arası (bot sınırı 1.75)", lambda r: r["c34"] and r["d"] in ("mola", "arasi"), lambda r: ob(r["k"][2]))
tablo("VOLKANO ORANI × TARAF · Ç3+Ç4 mola/arası", lambda r: r["c34"] and r["d"] in ("mola", "arasi"), lambda r: (r["s"]["taraf"], ob(r["k"][2])))
tablo("VOLKANO ORANI · tümü", lambda r: True, lambda r: ob(r["k"][2]))
