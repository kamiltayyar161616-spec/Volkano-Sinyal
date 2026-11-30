"""MAÇ ÖNÜ EN DEĞERSİZ ORANLAR — sonraki X saatte başlayacak maçlarda iddaa'nın Pinnacle/SBOBET/Crown (7M) adil fiyatına göre en ucuz verdiği
TÜM seçenekler (r = iddaa oranı × adil ihtimal ≤ eşik). mac_onu.py'nin hesabını kullanır ama HİÇBİR ŞEY YAZMAZ.
Çalıştır: cd /root/iddaa-bot && python3 /root/Volkano-Sinyal/onu_degersiz.py 1 0.50     (1 saat, r ≤ 0.50)"""
import os, re, statistics, sys, time
from datetime import datetime, timedelta, timezone
SAAT = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
ESIK = float(sys.argv[2]) if len(sys.argv) > 2 else 0.50
DEGERLI = ESIK >= 1.0          # 30.11: eşik ≥ 1 -> DEĞERLİ mod (r ≥ eşik)
gec = (lambda r: r >= ESIK) if DEGERLI else (lambda r: r <= ESIK)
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
import math


def _ms(a, b):
    return "1" if a > b else "0" if a == b else "2"


def _sk(x):
    try:
        a, b = (int(v) for v in str(x).replace(":", "-").split("-")); return a, b
    except ValueError:
        return None


def yeni_kosul(st, sov, n):
    """30.11 ek pazarlar (iddaa maç önü st kodu). Dönüş: f(x1, y1, x2, y2) -> bool (1Y ev/dep, 2Y ev/dep golleri) ya da 'ILKGOL:<1|2|yok>'."""
    n = str(n).strip(); L = B.num(sov)
    if st == "4":                                   # toplam gol aralığı
        ar = {"0-1 gol": (0, 1), "2-3 gol": (2, 3), "4-5 gol": (4, 5), "6+ gol": (6, 99)}.get(n)
        return ar and (lambda x1, y1, x2, y2: ar[0] <= x1 + y1 + x2 + y2 <= ar[1])
    if st in ("7", "700") and L is not None and abs(L * 2 - round(L * 2)) < 1e-9 and round(L * 2) % 2 == 1:
        a_, b_ = [z.strip() for z in n.split(" ve ")] if " ve " in n else (None, None)
        if st == "7" and a_ in ("1", "0", "2") and b_ in ("Alt", "Üst"):      # MS + Alt/Üst
            return lambda x1, y1, x2, y2: _ms(x1 + x2, y1 + y2) == a_ and ((x1 + y1 + x2 + y2 > L) == (b_ == "Üst"))
        if st == "700" and a_ in ("Alt", "Üst") and b_ in ("Var", "Yok"):    # Alt/Üst + KG
            return lambda x1, y1, x2, y2: ((x1 + y1 + x2 + y2 > L) == (a_ == "Üst")) and (((x1 + x2) > 0 and (y1 + y2) > 0) == (b_ == "Var"))
        return None
    if st == "90":                                  # İY/MS
        z = n.split("/")
        if len(z) == 2 and set(z) <= {"1", "0", "2"}:
            return lambda x1, y1, x2, y2: _ms(x1, y1) == z[0] and _ms(x1 + x2, y1 + y2) == z[1]
        return None
    if st == "86":                                  # MS doğru skor
        k = _sk(n)
        return k and (lambda x1, y1, x2, y2: (x1 + x2, y1 + y2) == k)
    if st == "718":                                 # İY skor + MS skor
        z = n.split()
        if len(z) == 2 and _sk(z[0]) and _sk(z[1]):
            k1, k2 = _sk(z[0]), _sk(z[1])
            return lambda x1, y1, x2, y2: (x1, y1) == k1 and (x1 + x2, y1 + y2) == k2
        return None
    if st == "11":                                  # kazanma farkı
        if n == "0":
            return lambda x1, y1, x2, y2: x1 + x2 == y1 + y2
        m = re.match(r"(Ev|Dep) (\d)(\+?)$", n)
        if m:
            k, art, ev = int(m.group(2)), bool(m.group(3)), m.group(1) == "Ev"
            def f(x1, y1, x2, y2):
                d = (x1 + x2 - y1 - y2) * (1 if ev else -1)
                return d >= k if art else d == k
            return f
        return None
    if st == "87":                                  # ilk golü kim atar
        return {"1": "ILKGOL:1", "2": "ILKGOL:2", "Gol Olmaz": "ILKGOL:yok"}.get(n)
    if st == "863" and L is not None and abs(L * 2 - round(L * 2)) < 1e-9 and round(L * 2) % 2 == 1:   # 2 yollu handikap (MS, ev sahibine)
        return {"1": lambda x1, y1, x2, y2: x1 + x2 + L > y1 + y2, "2": lambda x1, y1, x2, y2: x1 + x2 + L < y1 + y2}.get(n)
    return None


YENI_AD = {"4": "Toplam gol", "7": "MS+A/Ü", "700": "A/Ü+KG", "90": "İY/MS", "86": "Doğru skor", "718": "İY+MS skor",
           "11": "Kazanma farkı", "87": "İlk gol"}      # 863 çıkarıldı: gol handikapı değil (oranlar korner/başka pazar gibi)


def ortak(lh, la):
    """1Y ve 2Y bağımsız Poisson (1Y payı IY_PAY) -> [(x1, y1, x2, y2, w)]"""
    def yari(a, b):
        pa, pb = T.pmf(a), T.pmf(b)
        return [(x, y, pa[x] * pb[y]) for x in range(9) for y in range(9) if pa[x] * pb[y] > 1e-6]
    H1, H2 = yari(lh * M.IY_PAY, la * M.IY_PAY), yari(lh * (1 - M.IY_PAY), la * (1 - M.IY_PAY))
    return [(x1, y1, x2, y2, w1 * w2) for x1, y1, w1 in H1 for x2, y2, w2 in H2 if w1 * w2 > 1e-9]


TUM = []          # bütün değerlendirilen seçenekler (en ucuzları göstermek için)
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
    J = [ortak(lh, la) for lh, la in K]
    try:
        dt = B.s.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{e['i']}", timeout=10).json().get("data") or {}
    except Exception:
        continue
    for m in dt.get("m", []):
        mp = M.MAP.get(str(m.get("st")))
        if not mp and m.get("s") == 1 and str(m.get("st")) in YENI_AD:
            st = str(m.get("st"))
            for o in m.get("o", []):
                odd, k = B.num(o.get("odd")), yeni_kosul(st, m.get("sov"), o.get("n"))
                if not k or not odd or odd <= 1.0:
                    continue
                if isinstance(k, str):
                    ps = []
                    for lh, la in K:
                        p0 = math.exp(-(lh + la))
                        ps.append(p0 if k.endswith("yok") else (1 - p0) * (lh if k.endswith("1") else la) / (lh + la))
                    p = statistics.median(ps)
                else:
                    p = statistics.median(sum(w for x1, y1, x2, y2, w in Jb if k(x1, y1, x2, y2)) for Jb in J)
                if p < 0.03:
                    continue
                r = odd * p
                row = (r, d, f"{e.get('hn')} - {e.get('an')}", YENI_AD[st], o.get("n"), m.get("sov"), odd, 1 / p, "MS")
                TUM.append(row)
                if gec(r):
                    OUT.append(row)
            continue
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
            row = (r, d, f"{e.get('hn')} - {e.get('an')}", ad, o.get("n"), m.get("sov"), odd, 1 / p, zaman)
            TUM.append(row)
            if gec(r):
                OUT.append(row)
    time.sleep(0.2)
OUT.sort(reverse=DEGERLI)
print(f"eşleşen {esl} · 7M'de oranı olmayan {verisiz}\n")
print(f"MAÇ ÖNÜ r {'≥' if DEGERLI else '≤'} {ESIK} · {len(OUT)} oran (r = iddaa × adil ihtimal; normal ~0.85-0.90; İY/2Y yaklaşık)")
for r, d, mac, ad, n, sov, odd, adil, zaman in OUT:
    print(f"  r {r:.2f} · {datetime.fromtimestamp(d, TR):%H:%M} {mac[:40]:40s} · {ad} {n}{' ' + str(sov) if sov is not None else ''} · iddaa {odd} · adil {adil:.2f}")
print(f"\nEN {'DEĞERLİ' if DEGERLI else 'UCUZ'} 25 (eşikten bağımsız, {len(TUM)} seçenek tarandı):")
for r, d, mac, ad, n, sov, odd, adil, zaman in sorted(TUM, reverse=DEGERLI)[:25]:
    print(f"  r {r:.2f} · {datetime.fromtimestamp(d, TR):%d.%m %H:%M} {mac[:40]:40s} · {ad} {n}{' ' + str(sov) if sov is not None else ''} · iddaa {odd} · adil {adil:.2f}")
print(f"\nKAPSANMAYAN iddaa PAZARLARI ({len(YOK)} tür) — eklemek için:")
for st, (n, alan, sec) in sorted(YOK.items(), key=lambda z: -z[1][0]):
    print(f"  st {st:5s} {n:4d} maçta · alanlar {alan} · seçenekler {sorted(sec)[:12]}")
