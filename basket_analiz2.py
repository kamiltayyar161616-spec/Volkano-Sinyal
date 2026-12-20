"""Basket analiz v2 — MAÇ BAZLI (sadece okur). Bir maçtaki onlarca sinyal tek örnek sayılmasın:
her (maç, tür, taraf) için İLK sinyal; ayrıca 'iddaa biliyor mu' göstergeleri:
  ucuz : değer derinliği, ısrar (aynı maçta aynı taraf kaç kez ucuzladı), ⏸ duraklama, çeyrek, sinyal sırası (ilk / sonraki)
  ani  : Volkano 60 sn içinde iddaa yönüne ≥1 sayı TAKİP etti mi (iddaa önden gitti = biliyordu), fark, turda sayı
ROI: Volkano ana barem oranı, vergi %12 kârdan."""
import json, sqlite3, sys
from collections import defaultdict
DB = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/data/basket.db"
c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
S = [dict(r) for r in c.execute("SELECT * FROM sinyal WHERE sonuc_t IS NOT NULL AND son_se IS NOT NULL AND kesin IN (1,2) AND tip IN ('ucuz','ani') ORDER BY t")]
def top(s): return {140: s["son_se"] + s["son_sd"], 615: s["son_se"], 616: s["son_sd"]}.get(s["pazar"] or 140)
def sonuc(s):
    vk = json.loads(s["vk"] or "{}")
    if "+0" not in vk or s["pazar"] == 64: return None
    L, od = vk["+0"]; t = top(s)
    if t is None or t == L: return None
    tut = t > L if s["taraf"] == "Üst" else t < L
    return tut, ((od - 1) * 0.88 if tut else -1.0)
R = []
sira = defaultdict(int)
for s in S:
    k = sonuc(s)
    if not k: continue
    a = (s["iid"], s["tip"], s["taraf"]); sira[a] += 1
    s["sira"], s["k"] = sira[a], k
    R.append(s)
n_mac = len({s["iid"] for s in R})
print(f"sonuçlu sinyal {len(R)} · farklı maç {n_mac}")
for s in R:
    s["ilk"] = s["sira"] == 1
    s["israr"] = sira[(s["iid"], s["tip"], s["taraf"])]
    z = json.loads(s["takip"] or "{}") if s["tip"] == "ani" else {}
    sg = 1 if s["taraf"] == "Üst" else -1
    s["takip60"] = (sg * ((z.get("60") or z.get("30") or z.get("15")) - z["0"]) if z.get("0") is not None and (z.get("60") or z.get("30") or z.get("15")) is not None else None)
def tablo(baslik, filtre, anahtar):
    G = defaultdict(list)
    for s in R:
        if filtre(s):
            k = anahtar(s)
            if k is not None: G[k].append(s)
    if not G: return
    print(f"\n== {baslik} ==\n{'grup':<30}{'maç':>5}{'isabet':>8}{'ROI':>7}")
    for k in sorted(G, key=str):
        L = G[k]; w = sum(x["k"][0] for x in L); roi = sum(x["k"][1] for x in L) / len(L)
        print(f"{str(k):<30}{len(L):>5}{100*w/len(L):>7.0f}%{100*roi:>6.0f}%")
ilk = lambda s: s["ilk"]
tablo("MAÇ BAZLI · tür/taraf (her maçta ilk sinyal)", ilk, lambda s: (s["tip"], s["taraf"]))
tablo("İLK mi SONRAKİ mi (tüm sinyaller)", lambda s: True, lambda s: (s["tip"], s["taraf"], "ilk" if s["ilk"] else "sonraki"))
tablo("UCUZ · değer derinliği (ilk)", lambda s: s["ilk"] and s["tip"] == "ucuz", lambda s: (s["taraf"], "≤0.55" if s["deger"] <= .55 else "0.55-0.62" if s["deger"] <= .62 else "0.62-0.66"))
tablo("UCUZ · ısrar = aynı maçta aynı taraf kaç kez (ilk)", lambda s: s["ilk"] and s["tip"] == "ucuz", lambda s: (s["taraf"], "1 kez" if s["israr"] == 1 else "2-3" if s["israr"] <= 3 else "4+"))
tablo("UCUZ · çeyrek (ilk)", lambda s: s["ilk"] and s["tip"] == "ucuz", lambda s: (s["taraf"], (s["dk"] or "?")[:2]))
tablo("UCUZ · pazar (ilk)", lambda s: s["ilk"] and s["tip"] == "ucuz", lambda s: (s["taraf"], {140: "maç", 615: "ev", 616: "dep"}.get(s["pazar"], s["pazar"])))
tablo("ANİ · Volkano takip etti mi (60 sn, iddaa yönüne) — tüm", lambda s: s["tip"] == "ani" and s["takip60"] is not None, lambda s: (s["taraf"], "takip ≥1" if s["takip60"] >= 1 else "takip yok"))
tablo("ANİ · güç (ilk)", lambda s: s["ilk"] and s["tip"] == "ani", lambda s: (s["taraf"], "3+" if s["guc"] >= 3 else s["guc"]))
tablo("ANİ · turda sayı (ilk)", lambda s: s["ilk"] and s["tip"] == "ani", lambda s: (s["taraf"], "0 sayı" if not s["puan_pencere"] else "sayılı"))
tablo("ANİ · fark iddaa−Volkano (ilk)", lambda s: s["ilk"] and s["tip"] == "ani" and s["fark"] is not None, lambda s: (s["taraf"], "≥3" if abs(s["fark"]) >= 3 else "1.5-3" if abs(s["fark"]) >= 1.5 else "<1.5"))
