"""Basket ZAMANLAMA analizi — SADECE OKUR. Sinyal ne zaman gelirse kazanıyor?
Duruş (skor sabit süre, kartta ⏸): oyun (akarken) · ⏸60-100 sn (mola) · ⏸100-300 sn (çeyrek arası) · ⏸300+ (devre arası)
Çeyrek: Ç1..Ç4. Her (maç, tür, taraf, duruş, çeyrek) için İLK sinyal sayılır (maç başına şişme yok).
ROI: Volkano ana barem oranı, vergi %12 kârdan · kesin (Goaloo) + son görülen skorla kapanmış sinyaller."""
import json, re, sqlite3, sys
from collections import defaultdict
TAZE = "snapshot" not in sys.argv
DB = next((a for a in sys.argv[1:] if a.endswith(".db")), "/root/Volkano-Sinyal/data/basket.db")
print("oran kaynağı:", "TAZE (maç sayfası, gerçek)" if TAZE else "SNAPSHOT (şişik, eski)")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True); c.row_factory = sqlite3.Row
S = [dict(r) for r in c.execute("SELECT * FROM sinyal WHERE sonuc_t IS NOT NULL AND son_se IS NOT NULL AND kesin IN (1,2) AND tip IN ('ucuz','ani') ORDER BY t")]
def sonuc(s):
    vk = json.loads((s.get("vk_taze") if TAZE else s["vk"]) or "{}")       # 21.12: varsayılan GERÇEK (taze) Volkano oranı; "snapshot" argümanı eski şişik oranlar
    if "+0" not in vk or s["pazar"] == 64: return None
    L, od = vk["+0"]; t = {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}.get(s["pazar"] or 140)
    if t is None or t == L: return None
    tut = t > L if s["taraf"] == "Üst" else t < L
    return tut, ((od - 1) * 0.88 if tut else -1.0), od
def durus(dk):
    m = re.search(r"⏸(\d+)", dk or "")
    if not m: return "oyun"
    x = int(m.group(1))
    return "⏸ mola 60-100" if x < 100 else "⏸ çeyrek arası 100-300" if x < 300 else "⏸ devre arası 300+"
G, gor = defaultdict(list), set()
for s in S:
    k = sonuc(s)
    if not k: continue
    d, q = durus(s["dk"]), (s["dk"] or "?")[:2]
    a = (s["iid"], s["tip"], s["taraf"], d, q)
    if a in gor: continue
    gor.add(a)
    G[(s["tip"], s["taraf"], d, q)].append(k)
    G[(s["tip"], s["taraf"], d, "tümü")].append(k)
print(f"sinyal {len(S)} · farklı maç {len({s['iid'] for s in S})}\n")
print(f"{'tür':<6}{'taraf':<5}{'duruş':<24}{'çeyrek':<7}{'n':>4}{'isabet':>8}{'ROI':>7}{'ort.oran':>9}")
for k in sorted(G, key=lambda x: (x[0], x[1], x[2], x[3] != "tümü", x[3])):
    L = G[k]
    if len(L) < 3 and k[3] != "tümü": continue
    w = sum(x[0] for x in L); roi = sum(x[1] for x in L) / len(L); od = sum(x[2] for x in L) / len(L)
    print(f"{k[0]:<6}{k[1]:<5}{k[2]:<24}{k[3]:<7}{len(L):>4}{100*w/len(L):>7.0f}%{100*roi:>6.0f}%{od:>9.2f}")
