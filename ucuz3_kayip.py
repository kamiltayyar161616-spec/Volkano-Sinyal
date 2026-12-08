"""09.12 kullanıcı: "3+ kusursuz olmalı" — 3+ (ve karşılaştırma için 2'li) Üst sinyallerinin HER BİRİ, özellikleri ve sonucu. SADECE OKUR.
Kaybeden (+2 gol gelmedi / +1 gol gelmedi) sinyallerin ortak özelliğini bulmak için: dakika, skor, en düşük/yüksek değer, Pinnacle'ın
en alt çizgi ihtimali, iddaa son 2 dk düşüşü, son golden bu yana geçen süre, kırmızı kart, lig tipi (U19/U21/kadın).
Kullanım: python3 ucuz3_kayip.py [gün=30] [en_az=3]"""
import os
import re
import sqlite3
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import iddaa_skor

GUN = int(sys.argv[1]) if len(sys.argv) > 1 else 30
EN_AZ = int(sys.argv[2]) if len(sys.argv) > 2 else 3
TR = timezone(timedelta(hours=3))
u = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'ucuz_bot.db')}?mode=ro", uri=True, timeout=30)
sinir = int(time.time()) - GUN * 86400
SK = defaultdict(list)
for iid, t, g1, g2 in u.execute("SELECT iid, t, g1, g2 FROM skor ORDER BY t"):
    SK[iid].append((t, g1, g2))
G = defaultdict(lambda: defaultdict(list))
for t, iid, mac, lig, dk, g1, g2, cz, o, adil, r, kirm, dus in u.execute(
        "SELECT t, iid, mac, lig, dk, g1, g2, cz, oran, adil, r, kirmizi, idd_dus FROM iz WHERE t > ? AND sinyal LIKE 'Üst%' ORDER BY t", (sinir,)):
    G[(iid, g1, g2)][t // 60].append(dict(t=t, mac=mac, lig=lig or "", dk=dk, cz=cz, o=o, adil=adil, r=r, kirm=kirm, dus=dus))


def ilk_gol(iid, t, g):
    L = SK.get(iid) or []
    for i, (tt, a1, a2) in enumerate(L):
        if tt <= t or a1 + a2 <= g:
            continue
        if any(x[1] + x[2] < a1 + a2 for x in L[i + 1:] if x[0] - tt <= 120):
            continue                                     # iptal edilen gol
        return tt - t
    return None


def son_gol(iid, t, g):
    """sinyalden önceki son gol kaç sn önce (skor bu değere ilk ne zaman geldi)"""
    L = [x for x in (SK.get(iid) or []) if x[0] <= t]
    for tt, a1, a2 in L:
        if a1 + a2 == g:
            return t - tt
    return None


S = []
for (iid, g1, g2), D in G.items():
    m, an = max(D.items(), key=lambda z: (len({x["cz"] for x in z[1]}), -z[0]))
    czs = sorted({x["cz"] for x in an})
    if len(czs) < EN_AZ:
        continue
    x0 = min(an, key=lambda x: x["cz"])
    if x0["dk"] >= 75:
        continue
    try:
        r = iddaa_skor.sonuc(iid)
    except Exception:
        r = None
    if not r or r[0] is None:
        continue
    g = g1 + g2
    ek = r[0] + r[1] - g
    rs = [x["r"] for x in an]
    lig = x0["lig"].lower() + " " + x0["mac"].lower()
    S.append(dict(n=len(czs), t=an[0]["t"], mac=x0["mac"], lig=x0["lig"], dk=x0["dk"], skor=f"{g1}-{g2}", g=g, son=f"{r[0]}-{r[1]}", ek=ek,
                  dmin=min(rs), dmax=max(rs), alt=czs[0], alt_fark=czs[0] - g, p_alt=round(1 / x0["adil"], 2) if x0["adil"] else None,
                  dus=max((x["dus"] or 0) for x in an), kirm=any(x["kirm"] for x in an), ilk=ilk_gol(iid, an[0]["t"], g),
                  songol=son_gol(iid, an[0]["t"], g),
                  genc=bool(re.search(r"u1\d|u2\d|youth|reserve|\(k\)|women|kadın|\(w\)", lig))))
S.sort(key=lambda s: s["t"])

print(f"=== {GUN} gün · {'3+' if EN_AZ >= 3 else '2+'} Üst sinyali (75'+ hariç) · {len(S)} maç · iddaa resmi sonuç ===")
print("tarih saat  dk skor  n dmin dmax altÇz p_alt düşüş songol  genç kırm | son   ek  +1 +2 ilkgol | maç")
for s in S:
    print(f"{datetime.fromtimestamp(s['t'], TR):%d.%m %H:%M} {s['dk']:3.0f} {s['skor']:4} {s['n']} {s['dmin']:.2f} {s['dmax']:.2f} "
          f"{s['alt']:4g} {s['p_alt'] or 0:5.2f} {s['dus'] or 0:5.2f} {(str(s['songol'] // 60) + 'dk') if s['songol'] is not None else '-':>6} "
          f"{'E' if s['genc'] else '-':>4} {'🟥' if s['kirm'] else '-':>4} | {s['son']:5} {s['ek']:2d} {'✓' if s['ek'] >= 1 else '✗':>3} {'✓' if s['ek'] >= 2 else '✗':>2} "
          f"{(str(round(s['ilk'] / 60, 1)) + 'dk') if s['ilk'] is not None else 'yok':>6} | {s['mac'][:34]}")


def bol(ad, f):
    D = defaultdict(list)
    for s in S:
        k = f(s)
        if k is not None:
            D[k].append(s)
    print(f"\n{ad}:")
    for k in sorted(D, key=str):
        L = D[k]; n = len(L)
        print(f"  {str(k):22} n={n:3d} · golsüz %{100 * sum(s['ek'] <= 0 for s in L) / n:3.0f} · +1 %{100 * sum(s['ek'] >= 1 for s in L) / n:3.0f}"
              f" · +2 %{100 * sum(s['ek'] >= 2 for s in L) / n:3.0f} · +3 %{100 * sum(s['ek'] >= 3 for s in L) / n:3.0f}")


bol("aynı anda kaç sinyal", lambda s: s["n"])
bol("dakika", lambda s: "0-20'" if s["dk"] < 20 else "20-35'" if s["dk"] < 35 else "35-50'" if s["dk"] < 50 else "50-74'")
bol("en düşük değer (dmin)", lambda s: "<0.15" if s["dmin"] < 0.15 else "0.15-0.20" if s["dmin"] < 0.20 else "0.20-0.25" if s["dmin"] < 0.25 else "≥0.25")
bol("en yüksek değer (dmax)", lambda s: "<0.40" if s["dmax"] < 0.40 else "0.40-0.45" if s["dmax"] < 0.45 else "≥0.45")
bol("en alt çizgi skordan uzaklık", lambda s: f"+{s['alt_fark']:g}")
bol("Pinnacle en alt çizgi ihtimali", lambda s: None if s["p_alt"] is None else "<0.20" if s["p_alt"] < 0.20 else "0.20-0.30" if s["p_alt"] < 0.30 else "0.30-0.45" if s["p_alt"] < 0.45 else "≥0.45")
bol("iddaa son 2 dk düşüşü", lambda s: "düşüş ≥%5" if (s["dus"] or 0) >= 0.05 else "düşüş yok")
bol("son golden bu yana", lambda s: None if s["songol"] is None else "<2 dk (gol yeni)" if s["songol"] < 120 else "2-10 dk" if s["songol"] < 600 else "10+ dk")
bol("skor", lambda s: "0-0" if s["g"] == 0 else "1 gol" if s["g"] == 1 else "2 gol" if s["g"] == 2 else "3+ gol")
bol("genç/kadın/rezerv", lambda s: "evet" if s["genc"] else "hayır")
bol("kırmızı kart", lambda s: "var" if s["kirm"] else "yok")
