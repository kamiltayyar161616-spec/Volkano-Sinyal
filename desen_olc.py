"""09.12 kullanıcı (Bayern–Slavia, AEK–Galatasaray): iki desen ölçümü — SADECE OKUR.
A) Ucuz A/Ü: aynı anda 1 / 2 / 3+ Üst sinyali -> kaç gol daha, ilk gol ne zaman (iptal edilen goller sayılmaz)
B) Aynı takımın gol Üst'ü (ev/dep gol A/Ü, çizgi > takımın golü) 10 dk içinde kaç ayrı dakikada ucuz (değer ≤ ESIK) ->
   o takım tekrar gol atıyor mu, kaç dakikada; Pinnacle'ın ihtimali ve 1xBet ≈ 0.94/Pinnacle fiyatıyla ROI
Kullanım: python3 desen_olc.py [gün=14] [eşik=0.60]"""
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict

import iddaa_sinyal as IS
import iddaa_skor

GUN = int(sys.argv[1]) if len(sys.argv) > 1 else 14
ESIK = float(sys.argv[2]) if len(sys.argv) > 2 else 0.60
KOK = os.path.dirname(os.path.abspath(__file__))
sinir = int(time.time()) - GUN * 86400
u = sqlite3.connect(f"file:{os.path.join(KOK, 'data', 'ucuz_bot.db')}?mode=ro", uri=True, timeout=30)
SK = defaultdict(list)
for iid, t, g1, g2 in u.execute("SELECT iid, t, g1, g2 FROM skor WHERE t > ? ORDER BY t", (sinir - 86400,)):
    SK[iid].append((t, g1, g2))
_res = {}


def sonuc(iid):
    if iid not in _res:
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        _res[iid] = (r[0], r[1]) if r and r[0] is not None else None
    return _res[iid]


def ilk_gol(iid, t, g1, g2):
    L = SK.get(iid)
    if not L:
        return None
    for i, (tt, a1, a2) in enumerate(L):                  # iptal edilmeyen ilk gol (herhangi takım)
        if tt <= t or a1 + a2 <= g1 + g2:
            continue
        if any(x[1] + x[2] < a1 + a2 for x in L[i + 1:] if x[0] - tt <= IS.KALICI):
            continue
        return tt - t
    return -1


def yuz(a, n):
    return f"%{100 * a / n:.0f}" if n else "-"


# ---------------------------------------------------------------- A
G = defaultdict(lambda: defaultdict(set))
ILK = {}
for t, iid, dk, g1, g2, cz in u.execute("SELECT t, iid, dk, g1, g2, cz FROM iz WHERE t > ? AND sinyal LIKE 'Üst%' ORDER BY t", (sinir,)):
    G[(iid, g1, g2)][t // 60].add(cz)
    ILK.setdefault((iid, g1, g2, t // 60), (t, dk))
A = defaultdict(list)
for (iid, g1, g2), D in G.items():
    m, cz = max(D.items(), key=lambda z: (len(z[1]), -z[0]))    # en kalabalık an (eşitse ilki)
    t, dk = ILK[(iid, g1, g2, m)]
    if dk >= 75:
        continue
    r = sonuc(iid)
    if not r:
        continue
    ek = r[0] + r[1] - g1 - g2
    gs = ilk_gol(iid, t, g1, g2)
    n = len(cz)
    A[("3+" if n >= 3 else str(n), "<50'" if dk < 50 else "50-74'")].append((ek, gs))
print(f"=== A) UCUZ A/Ü · aynı anda kaç Üst sinyali · son {GUN} gün (75'+ hariç, iddaa resmi sonuç, iptal goller sayılmaz) ===")
print(f"{'grup':16} {'n':>4} {'golsüz':>7} {'+1':>5} {'+2':>5} {'+3':>5} {'ort ek':>7} {'ilk gol medyan':>15} {'10 dk içinde':>12}")
for k in sorted(A):
    L = A[k]; n = len(L)
    gs = sorted(g for _, g in L if g is not None and g >= 0)
    print(f"{k[0] + 'li · ' + k[1]:16} {n:4d} {yuz(sum(e <= 0 for e, _ in L), n):>7} {yuz(sum(e >= 1 for e, _ in L), n):>5} {yuz(sum(e >= 2 for e, _ in L), n):>5} "
          f"{yuz(sum(e >= 3 for e, _ in L), n):>5} {sum(e for e, _ in L) / n:7.2f} {(f'{gs[len(gs) // 2] / 60:.1f} dk' if gs else '-'):>15} "
          f"{yuz(sum(g <= 600 for g in gs), len(gs)) if gs else '-':>12}")

# ---------------------------------------------------------------- B
print(f"\n=== B) AYNI TAKIMIN GOL ÜST'Ü TEKRAR UCUZ · değer ≤ {ESIK} · 10 dk penceresi ===")
T = defaultdict(list)                                       # (iid, takım, g1, g2) -> [(t, dk, p_takım)]
PT = {}
try:
    f = open("/root/iddaa-bot/test_tum.jsonl", encoding="utf-8", errors="ignore")
except FileNotFoundError:
    f = []
for l in f:
    if '"203"' not in l and '"207"' not in l and "203," not in l and "207," not in l:
        continue
    try:
        x = json.loads(l)
        st, t = str(x["st"]), int(x["t"])
        if st not in ("203", "207") or str(x["n"]) != "Üst" or t < sinir:
            continue
        g1, g2, L = int(x["g1"]), int(x["g2"]), float(x["sov"])
        o, p, dk = float(x["odd"]), float(x["p"]), float(x["dk"])
    except (ValueError, KeyError, TypeError):
        continue
    tk = "EV" if st == "203" else "DEP"
    gt = g1 if tk == "EV" else g2
    if L <= gt or dk > 85:
        continue
    k = (int(x["iid"]), tk, g1, g2)
    if abs(L - (gt + 0.5)) < 1e-9:
        PT.setdefault(k, []).append((t, p))                  # Pinnacle: takım 1 gol daha
    if o * p <= ESIK and 0.02 <= p <= 0.98:
        T[k].append((t, dk))
B = defaultdict(list)
for k, L in T.items():
    iid, tk, g1, g2 = k
    L.sort()
    t0 = L[0][0]
    dakika = sorted({t // 60 for t, _ in L if t - t0 <= 600})
    tekrar = len(dakika)
    r = sonuc(iid)
    if not r:
        continue
    tson = r[0] if tk == "EV" else r[1]
    gt = g1 if tk == "EV" else g2
    w = tson > gt
    sg = IS.sonraki_gol(SK.get(iid) or [], t0, g1, g2)       # iptal edilmeyen ilk gol, kim attı
    ps = [p for t, p in PT.get(k, []) if abs(t - t0) <= 180]
    p = ps[0] if ps else None
    dkb = "<46'" if L[0][1] < 46 else "46-85'"
    B[("3+" if tekrar >= 3 else str(tekrar), dkb)].append((w, p, sg, tk))
print(f"{'tekrar · dk':16} {'n':>4} {'takım gol':>9} {'pinnacle':>8} {'ROI~1xBet':>9} {'sonraki gol o':>13} {'gol medyan':>10}")
for k in sorted(B):
    L = B[k]; n = len(L)
    Lp = [(w, p) for w, p, _, _ in L if p]
    roi = sum((0.94 / p - 1) if w else -1 for w, p in Lp) / len(Lp) if Lp else None
    so = [sg for _, _, sg, _ in L if sg]
    ayni = [sg for _, _, sg, tk in L if sg and sg[1] == tk]
    gm = sorted(s[0] for s in ayni)
    print(f"{k[0] + ' kez · ' + k[1]:16} {n:4d} {yuz(sum(w for w, *_ in L), n):>9} {(f'%{100 * sum(p for _, p in Lp) / len(Lp):.0f}' if Lp else '-'):>8} "
          f"{(f'{100 * roi:+.0f}%' if roi is not None else '-'):>9} {yuz(len(ayni), len(so)) if so else '-':>13} {(f'{gm[len(gm) // 2] / 60:.1f} dk' if gm else '-'):>10}")
print("\nNot: 'takım gol' = o takım maç sonuna kadar en az 1 gol daha attı (iddaa resmi sonuç). 'sonraki gol o' = maçtaki bir sonraki "
      "(iptal edilmemiş) golü o takım attı. ROI 1xBet fiyatı ≈ 0.94 / Pinnacle varsayımıyla (takım 1 gol daha).")
