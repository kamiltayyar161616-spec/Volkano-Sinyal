"""MAÇ ÖNÜ EN DEĞERSİZ ORANLAR — sonraki X saatte başlayacak maçlarda iddaa'nın Pinnacle/SBOBET/Crown (7M) adil fiyatına göre en ucuz verdiği
TÜM seçenekler (r = iddaa oranı × adil ihtimal ≤ eşik). mac_onu.py'nin hesabını kullanır ama HİÇBİR ŞEY YAZMAZ.
Çalıştır: cd /root/iddaa-bot && python3 /root/Volkano-Sinyal/onu_degersiz.py 1 0.50     (1 saat, r ≤ 0.50)"""
import os, statistics, sys, time
from datetime import datetime, timedelta, timezone
SAAT = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
ESIK = float(sys.argv[2]) if len(sys.argv) > 2 else 0.50
os.chdir("/root/iddaa-bot"); sys.path.insert(0, "/root/iddaa-bot")
sys.argv = [sys.argv[0], str(SAAT)]
import mac_onu as M
B, T = M.B, M.T
TR = timezone(timedelta(hours=3))

simdi = time.time()
P = B.m7_program()
C = {i: x for i, x in P.items() if x["durum"] not in (1, 2, 3, 4) and x["ko"] and 0 < x["ko"].timestamp() - simdi < SAAT * 3600 + 1200}
E = []
for e in B.s.get(M.NORMAL, timeout=20).json()["data"]["events"]:
    d = e.get("d") or 0
    d = d / 1000 if d > 1e12 else d
    if simdi + 60 < d < simdi + SAAT * 3600:
        E.append((d, e))
print(f"iddaa'da {SAAT:g} saat içinde başlayacak {len(E)} maç · 7M {len(C)} — taranıyor...", flush=True)
OUT, esl, verisiz = [], 0, 0
YOK = {}          # kapsanmayan iddaa pazarları: st -> [adet, örnek alanlar, seçenek adları]
for d, e in sorted(E, key=lambda z: z[0]):
    bul, gev = [], []
    for i, x in C.items():
        if abs(x["ko"].timestamp() - d) > 1200:
            continue
        a = B.m7_ad(i)
        if not a or not a[0]:
            continue
        if B.benzer(a[0], e.get("hn")) and B.benzer(a[1], e.get("an")):
            bul.append(i)
        elif B._gevsek(a[0], e.get("hn")) and B._gevsek(a[1], e.get("an")):
            gev.append(i)
    bul = bul or gev
    if len(bul) != 1:
        continue
    mid = bul[0]; esl += 1
    f = int(time.time() * 1000)
    OU, AH = M.oku(B.OUURL.format(id=mid, f=f)), M.oku(T.AHURL.format(id=mid, f=f))
    K = []
    for b in T.BUROLAR:
        if b in OU and b in AH:
            _, c1, u1, a1 = OU[b]; _, c2, u2, a2 = AH[b]
            lam = B.lam_bul(c1, 0, u1, a1)
            lh, la = T.ayir(lam, -c2, u2, a2)
            K.append((lh, la))
    if not K:
        verisiz += 1; continue
    G = {"MS": [T.izgara(0, 0, lh, la) for lh, la in K],
         "1Y": [T.izgara(0, 0, lh * M.IY_PAY, la * M.IY_PAY) for lh, la in K],
         "2Y": [T.izgara(0, 0, lh * (1 - M.IY_PAY), la * (1 - M.IY_PAY)) for lh, la in K]}
    try:
        dt = B.s.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{e['i']}", timeout=10).json().get("data") or {}
    except Exception:
        continue
    for m in dt.get("m", []):
        mp = M.MAP.get(str(m.get("st")))
        if not mp and m.get("s") == 1:
            y = YOK.setdefault(str(m.get("st")), [0, {k: v for k, v in m.items() if k != "o" and not isinstance(v, (list, dict))}, set()])
            y[0] += 1; y[2].update(str(o.get("n")) for o in m.get("o", []))
        if not mp or m.get("s") != 1:
            continue
        ad, kod, zaman = mp
        for o in m.get("o", []):
            odd, k = B.num(o.get("odd")), M.kosul(kod, m.get("sov"), o.get("n"))
            if not k or not odd or odd <= 1.0:
                continue
            p = statistics.median(T.olasilik(g, k) for g in G[zaman])
            if p < 0.03:
                continue
            r = odd * p
            if r <= ESIK:
                OUT.append((r, d, f"{e.get('hn')} - {e.get('an')}", ad, o.get("n"), m.get("sov"), odd, 1 / p, zaman))
    time.sleep(0.2)
OUT.sort()
print(f"eşleşen {esl} · 7M'de oranı olmayan {verisiz}\n")
print(f"MAÇ ÖNÜ r ≤ {ESIK} · {len(OUT)} oran (r = iddaa × adil ihtimal; normal ~0.85-0.90; İY/2Y yaklaşık)")
for r, d, mac, ad, n, sov, odd, adil, zaman in OUT:
    print(f"  r {r:.2f} · {datetime.fromtimestamp(d, TR):%H:%M} {mac[:40]:40s} · {ad} {n}{' ' + str(sov) if sov is not None else ''} · iddaa {odd} · adil {adil:.2f}")
print(f"\nKAPSANMAYAN iddaa PAZARLARI ({len(YOK)} tür) — eklemek için:")
for st, (n, alan, sec) in sorted(YOK.items(), key=lambda z: -z[1][0]):
    print(f"  st {st:5s} {n:4d} maçta · alanlar {alan} · seçenekler {sorted(sec)[:12]}")
