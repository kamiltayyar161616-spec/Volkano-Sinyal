"""Erken uyarı analizi — SADECE OKUR (ucuz_bot.db 'erken' tablosu).
Her uyarı: sonra Ucuz Üst sinyali geldi mi (kaç sn önce uyardık), gol geldi mi, maç sonu toplamı çizgiyi geçti mi,
o anki Volkano oranıyla oynasaydık isabet/ROI (vergi %12 kârdan) · sinyal anında bot oynadıysa o oranla karşılaştırma."""
import json, sqlite3, statistics, sys
from collections import defaultdict
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/ucuz_bot.db?mode=ro", uri=True)
R = c.execute("SELECT iid, t, t0, dk, g1, g2, L, oran, deger, vk, sinyal_t, gol_t FROM erken WHERE cozuldu=1 AND tip='yak2'").fetchall()
son = {iid: tp for iid, tp in c.execute("SELECT iid, MAX(g1 + g2) FROM skor GROUP BY iid")}
sonT = {iid: t for iid, t in c.execute("SELECT iid, MAX(t) FROM skor GROUP BY iid")}
oyn = {}
try:
    for x in open("/root/volkano-bot/iddaa_oynanan.jsonl"):
        j = json.loads(x)
        if j.get("durum") == "oynandi" and j.get("iid"):
            oyn[(int(j["iid"]), j.get("skor"))] = j.get("kabul_oran") or j.get("o")
except FileNotFoundError:
    pass
print(f"[YAMA-ERKEN3 · güç 2 yaklaşma] çözülen erken uyarı {len(R)} · farklı maç {len({r[0] for r in R})}")
G = defaultdict(list)
for iid, t, t0, dk, g1, g2, L, oran, deger, vk, st, gt in R:
    g = g1 + g2
    biten = son.get(iid) is not None
    tut = (son[iid] > L) if biten else None
    k = ("+0.5" if L - g < 1 else "+1.5", "dk<45" if (dk or 0) < 45 else "dk 45-70" if dk < 70 else "dk 70+")
    G[k].append(dict(sin=st is not None and st >= t, once=(st - t) if st else None, gol10=gt is not None and gt - t <= 600,
                     golsn=(gt - t) if gt else None, tut=tut, vk=vk, bot=oyn.get((iid, f"{g1}-{g2}")), deger=deger))
print(f"\n{'çizgi · dakika':<22}{'n':>4}{'güç2 geldi':>14}{'ort önde sn':>12}{'gol 10dk':>10}{'tuttu':>8}{'ROI@Volkano':>13}{'ort VK':>8}")
for k in sorted(G):
    L = G[k]; n = len(L)
    s = [x for x in L if x["sin"]]; on = [x["once"] for x in s if x["once"] is not None and x["once"] >= 0]
    T = [x for x in L if x["tut"] is not None and x["vk"]]
    roi = (sum(((x["vk"] - 1) * 0.88 if x["tut"] else -1) for x in T) / len(T)) if T else None
    print(f"{str(k):<22}{n:>4}{100*len(s)/n:>13.0f}%{(statistics.median(on) if on else 0):>12.0f}{100*sum(x['gol10'] for x in L)/n:>9.0f}%"
          f"{(100*sum(x['tut'] for x in T)/len(T) if T else 0):>7.0f}%{(f'{100*roi:+.0f}%' if roi is not None else '-'):>13}"
          f"{(statistics.mean([x['vk'] for x in L if x['vk']]) if any(x['vk'] for x in L) else 0):>8.2f}")
B = [x for L in G.values() for x in L if x["bot"] and x["vk"]]
if B:
    print(f"\nbotun sinyal anında oynadığı {len(B)} bahiste: erken Volkano oranı ort {statistics.mean(x['vk'] for x in B):.2f} · bot kabul oranı ort {statistics.mean(x['bot'] for x in B):.2f}")
