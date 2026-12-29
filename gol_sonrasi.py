"""YAMA35 raporu (SADECE OKUR): gol olmuş görünen sinyallerde Volkano 'skor+0.5 Üst' oynansaydı ne olurdu?
Sonuç: iddaa_skor.sonuc(iid). python3 gol_sonrasi.py"""
import json, sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import iddaa_skor
L = [json.loads(x) for x in open("/root/volkano-bot/gol_sonrasi.jsonl") if x.strip()]
n = w = 0; roi = 0.0
for r in L:
    try:
        s = iddaa_skor.sonuc(r["iid"]) if r.get("iid") else None
    except Exception:
        s = None
    if not (s and s[0] is not None) or not r.get("ust"):
        print(f"  - {r['mac'][:38]:38} Üst {r['yeni_cz']:g} @{r.get('ust')} · sonuç yok"); continue
    ok = s[0] + s[1] > r["yeni_cz"]; n += 1; w += ok; roi += (float(r["ust"]) - 1) if ok else -1
    print(f"  {'✅' if ok else '❌'} {r['mac'][:38]:38} [{r.get('kaynak')}] Üst {r['yeni_cz']:g} @{r['ust']} · skor {s[0]}-{s[1]}")
print(f"\nkayıt {len(L)} · sonuçlu {n} · tuttu {w} · ROI {100*roi/n:+.1f}% (vergisiz)" if n else f"\nkayıt {len(L)} · sonuçlu yok")
