"""WINGO TAM TARAMA (01.01 kullanıcı isteği) — bütün çekilişler: renk, küçük/büyük, tek/çift, içeride/dışarıda, sıcak/soğuk, toplamlar, saat/gün/dakika, önceki çekilişler, sıralar, tekrarlar.
"Ne olursa arkasından ne oluyor?" SADECE OKUR (veritabanına yazmaz, bahis yok). Sonuç: /root/wingo_tarama/OZET.txt
Her bulgu eski %60'ta aranır, yeni %40'ta sınanır. Sonra çekilişlerin sırası karıştırılıp aynı tarama sabaha kadar tekrarlanır: gerçek veri karışık veriden iyi değilse bulgu şanstır.
  python3 wingo_tarama.py baslat [08:00]  ·  durum  ·  dur"""
import math, os, re, subprocess, sys, time, traceback
C = os.environ.get("CIKTI", "/root/wingo_tarama"); sys.path[:0] = [p for p in ("/root/tam_tarama/lib", C + "/lib") if os.path.isdir(p)]
EN_AZ, VERGI, ESKI = 150, .12, .6; ODE = {"ilk sayı": 45, "ilk 5'te": 8, "son sayı": 45}; NET = {k: 1 + (v - 1) * (1 - VERGI) for k, v in ODE.items()}
RENK = ["Mor", "Sarı", "Yeşil", "Mavi", "Kırmızı", "Kahve", "Turuncu", "Siyah"]
sa = lambda: time.strftime("%d.%m %H:%M", time.gmtime(time.time() + 10800))


def yaz(s):
    print(sa(), s, flush=True); open(C + "/ilerleme.txt", "a").write(f"{sa()} {s}\n")


def baslat():
    bit = sys.argv[2] if len(sys.argv) > 2 else "08:00"; os.makedirs(C, exist_ok=True); open(C + "/ilerleme.txt", "w").close()
    try: import numpy
    except ImportError:
        print("numpy yükleniyor (sadece bu klasöre)...", flush=True); subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", C + "/lib", "--break-system-packages", "numpy"])
        if subprocess.run([sys.executable, "-c", f"import sys;sys.path.insert(0,'{C}/lib');import numpy"]).returncode: sys.exit("numpy kurulamadı, hiçbir şey başlamadı")
    bos = int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())[1]) // 1024; print(f"boş bellek {bos} MB")
    if bos < 600: sys.exit("DUR: boş bellek az, botu riske atmamak için başlatmadım. Bu satırı Claude'a at.")
    subprocess.run(["systemctl", "stop", "wingo-tarama"], capture_output=True); subprocess.run(["systemctl", "reset-failed", "wingo-tarama"], capture_output=True)
    r = subprocess.run(["systemd-run", "--unit=wingo-tarama", "-p", "Nice=19", "-p", "CPUWeight=10", "-p", "MemoryMax=450M", "-p", "MemorySwapMax=0", "-p", "OOMScoreAdjust=1000", "-E", "MALLOC_MMAP_THRESHOLD_=1000000", "-E", "OMP_NUM_THREADS=1", "-E", "OPENBLAS_NUM_THREADS=1", sys.executable, "-u", os.path.abspath(__file__), "calis", bit], capture_output=True, text=True)
    if r.returncode: sys.exit("başlatılamadı: " + r.stderr[-300:])
    print(f"BAŞLADI, geri planda {bit}'a kadar çalışacak. Termux'u kapatabilirsin. İlk 75 saniye:", flush=True); time.sleep(75); durum()


def durum():
    a = subprocess.run(["systemctl", "is-active", "wingo-tarama"], capture_output=True, text=True).stdout.strip(); print("çalışıyor" if a == "active" else "çalışmıyor (bitti ya da durdu)"); print("".join(open(C + "/ilerleme.txt").readlines()[-8:]))
    if a != "active": print(subprocess.run(["journalctl", "-u", "wingo-tarama", "-n", "6", "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout[-800:])


def yukle():
    import numpy as np, calendar
    if os.environ.get("WG_TEST"):
        r = np.random.default_rng(5); n = int(os.environ["WG_TEST"]); F = np.argsort(r.random((n, 48)), 1)[:, :35] + 1; t = 1.76e9 + np.arange(n) * 228.0; rd = np.arange(n) % 2600 + 1
        if os.environ.get("HILE"):                                  # sınama: 20'den sonra %30 ihtimalle ilk top 7
            for i in range(1, n):
                if F[i - 1, 0] == 20 and r.random() < .3: k = np.nonzero(F[i] == 7)[0]; (F[i].__setitem__([0, k[0]], F[i][[k[0], 0]]) if len(k) else F[i].__setitem__(0, 7))
        return F.astype(np.int16), t, rd
    U = re.search(r"postgresql://[^\"' \n]+", open("/root/wingo-oracle/.env").read()).group(0); R = []
    for l in subprocess.run(["psql", U, "-At", "-F", "|", "-P", "pager=off", "-c", "SELECT round, all_numbers, created_at FROM draws WHERE all_numbers IS NOT NULL ORDER BY id"], capture_output=True, text=True).stdout.splitlines():
        try:
            a, b, c = l.split("|"); n = [int(x) for x in b.split(",") if x.strip()][:35]
            if len(n) == 35 and len(set(n)) == 35 and min(n) > 0 and max(n) < 49: R.append((int(a or 0), n, calendar.timegm(time.strptime(c[:19], "%Y-%m-%d %H:%M:%S"))))
        except ValueError: continue
    K = [R[0]]
    for x in R[1:]:
        if x[1] != K[-1][1]: K.append(x)                             # aynı çekilişin çift kaydı
    yaz(f"okunan {len(R)}, çift kayıt {len(R) - len(K)}"); return np.array([x[1] for x in K], np.int16), np.array([x[2] for x in K], float), np.array([x[0] for x in K])


def hedefler(F):
    import numpy as np
    N = len(F); i = np.arange(N); A, T, P = [], [], []; pos = np.zeros((N, 49), np.int8); pos[i[:, None], F] = np.arange(1, 36); pos = pos[:, 1:]
    for ad, m, p in (("ilk sayı", pos == 1, 1 / 48), ("ilk 5'te", (pos > 0) & (pos < 6), 5 / 48), ("son sayı", pos == 35, 1 / 48), ("35'in içinde", pos > 0, 35 / 48)):
        A += [(ad, str(x)) for x in range(1, 49)]; T.append(m); P += [p] * 48
    f, s = F[:, 0], F[:, 34]; b = F[:, :5]; ek = lambda ad, sec, m, p: (A.append((ad, sec)), T.append(m[:, None]), P.append(p))
    for r in range(8): ek("ilk top rengi", f"{RENK[r]} ({r or 8},{(r or 8) + 8}..)", f % 8 == r, 1 / 8)
    q = 1 - math.comb(42, 5) / math.comb(48, 5)
    for r in range(8): ek("ilk 5'te renk var", f"{RENK[r]} ({r or 8},{(r or 8) + 8}..)", (b % 8 == r).any(1), q)
    for ad, x in (("ilk top", f), ("son top", s)):
        ek(ad, "küçük (1-24)", x <= 24, .5); ek(ad, "büyük (25-48)", x > 24, .5); ek(ad, "tek", x % 2 == 1, .5); ek(ad, "çift", x % 2 == 0, .5)
    top = b.sum(1); ek("ilk 5 toplamı", "küçük (122 ve altı)", top <= 122, .5); ek("ilk 5 toplamı", "büyük (123 ve üstü)", top > 122, .5); tk = (b % 2).sum(1); ek("ilk 5'te", "tek çoğunlukta", tk >= 3, .5); ek("ilk 5'te", "çift çoğunlukta", tk < 3, .5)
    return A, np.concatenate(T, 1), np.array(P, np.float32), pos


def kosullar(F, pos, t, rd, bag, zt):
    """her çekiliş için ÖNCEDEN bilinen durumlar -> [(başlık, kod dizisi, ad fonksiyonu)]"""
    import numpy as np
    N = len(F); L = []; on = lambda x, k=1: np.r_[np.full(k, -1), x[:-k]].astype(np.int64); bg = bag; b2 = bag & np.r_[False, bag[:-1]]; b3 = b2 & np.r_[False, False, bag[:-2]]
    def ek(baslik, x, ad, m=None): x = np.asarray(x, np.int64).copy(); x[~m if m is not None else x < 0] = -1; L.append((baslik, x.astype(np.int16), ad))
    tr = t + 10800; h, dk, sn = (tr // 3600 % 24).astype(int), (tr // 60 % 60).astype(int), (tr % 60).astype(int); g = ((tr // 86400 + 3) % 7).astype(int); ay = np.array([time.gmtime(x).tm_mday for x in tr]); G = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
    ek("saat", h, lambda k: f"saat {k:02}", zt); ek("gün", g, lambda k: G[k], zt); ek("dakika", dk, lambda k: f"dakika {k:02}", zt); ek("saniye", sn, lambda k: f"saniye {k:02}", zt); ek("ayın günü", ay, lambda k: f"ayın {k}'i", zt); ek("gün × saat", g * 24 + h, lambda k: f"{G[k // 24]} saat {k % 24:02}", zt); ek("günün 10 dakikalık dilimi", h * 6 + dk // 10, lambda k: f"{k // 6:02}:{k % 6}0-{k % 6}9", zt)
    for m in (7, 8, 10, 12, 48): ek("tur numarası", rd % m, lambda k, m=m: f"tur no {m}'e bölününce {k} kalan", rd > 0)
    for j, ad in ((0, "ilk topu"), (1, "2. topu"), (2, "3. topu"), (4, "5. topu"), (33, "34. topu"), (34, "son topu"), (14, "1. jackpot topu"), (18, "2. jackpot topu"), (22, "3. jackpot topu"), (26, "4. jackpot topu")): ek("önceki çekilişin topu", on(F[:, j]), lambda k, ad=ad: f"önceki {ad} {k}", bg)
    ek("iki önceki ilk top", on(F[:, 0], 2), lambda k: f"iki önceki ilk top {k}", b2); ek("üç önceki ilk top", on(F[:, 0], 3), lambda k: f"üç önceki ilk top {k}", b3)
    r = F[:, 0] % 8; bu = (F[:, 0] > 24).astype(int); te = (F[:, 0] % 2).astype(int); R = lambda k: RENK[k]; kb = lambda k, n: "-".join("KB"[k >> i & 1] for i in range(n - 1, -1, -1)); tc = lambda k, n: "-".join("ÇT"[k >> i & 1] for i in range(n - 1, -1, -1))
    ek("önceki renk", on(r), lambda k: f"önceki renk {R(k)}", bg); ek("son iki renk", on(r, 2) * 8 + on(r), lambda k: f"son iki renk {R(k // 8)} → {R(k % 8)}", b2); ek("renk + küçük/büyük", on(r) * 2 + on(bu), lambda k: f"önceki {R(k // 2)}, {'büyük' if k % 2 else 'küçük'}", bg); ek("renk × saat", on(r) * 24 + h, lambda k: f"önceki {R(k // 24)}, saat {k % 24:02}", bg & zt)
    for n, m in ((3, b3), (5, b3 & np.r_[[False] * 3, bag[:-3]] & np.r_[[False] * 4, bag[:-4]])):
        x = sum(on(bu, i + 1) << i for i in range(n)); y = sum(on(te, i + 1) << i for i in range(n)); ek(f"son {n} küçük/büyük", x, lambda k, n=n: f"son {n}: {kb(k, n)}", m); ek(f"son {n} tek/çift", y, lambda k, n=n: f"son {n}: {tc(k, n)}", m)
    def onda(ad, x, m, n=10):
        k = np.quantile(x, np.arange(1, n) / n); d = np.searchsorted(k, x, side="right"); u = np.r_[x.min(), k, x.max()]; ek("önceki toplam ve dağılım", on(d), lambda q: f"önceki {ad} {u[q]:.0f}-{u[q + 1]:.0f}", m)
    onda("ilk 5 toplamı", F[:, :5].sum(1), bg); onda("35 topun toplamı", F.sum(1, dtype=np.int64), bg); onda("ilk 10 top toplamı", F[:, :10].sum(1), bg); onda("son 5 toplamı", F[:, 30:].sum(1), bg); top3 = np.convolve(F[:, :5].sum(1, dtype=np.int64), np.ones(10, int))[:N]; onda("10 turluk ilk 5 toplamı", top3, bg & (np.arange(N) > 10))
    for ad, x in (("ilk 5'te büyük sayısı", (F[:, :5] > 24).sum(1)), ("ilk 5'te tek sayısı", (F[:, :5] % 2).sum(1)), ("35 içinde tek sayısı", (F % 2).sum(1)), ("35 içinde büyük sayısı", (F > 24).sum(1)), ("ilk 5'te farklı renk", np.array([len(set(z)) for z in (F[:, :5] % 8).tolist()])), ("ilk 5'te ardışık sayı çifti", (np.diff(np.sort(F[:, :5], 1), axis=1) == 1).sum(1))): ek("önceki toplam ve dağılım", on(x), lambda k, ad=ad: f"önceki {ad} {k}", bg)
    i5 = (pos > 0) & (pos < 6); ek("önceki toplam ve dağılım", on(np.r_[0, (i5[1:] & i5[:-1]).sum(1)]), lambda k: f"önceki iki turun ilk 5'inde {k} ortak sayı", b2)
    for q in range(8): z = (F % 8 == q).sum(1); ek("önceki turda renk adedi", on(z), lambda k, q=q: f"önceki 35'te {RENK[q]} {k} adet", bg); ek("renk adedi + ilk top", np.where(on(r) == q, on(z), -1), lambda k, q=q: f"önceki ilk top {RENK[q]} ve 35'te {k} adet {RENK[q]}", bg & (on(r) == q))
    for x in range(48): ek("önceki turda dışarıda", on(pos[:, x] == 0), lambda k, x=x: f"{x + 1} önceki turda {'DIŞARIDA' if k else 'içeride'}", bg)
    for x in range(48): ek("önceki turda ilk 5'te", on(i5[:, x]), lambda k, x=x: f"{x + 1} önceki turda ilk 5'te {'VAR' if k else 'yok'}", bg)
    return L


HAV = ("ilk sayı", "ilk 5'te", "son sayı", "35'in içinde")


def sayilar(F, pos, bag):
    """her çekiliş × 48 sayı için geçmişten gelen özellikler (sıcak/soğuk, bekleme, içeride/dışarıda, sıra, uzaklık) -> [(başlık, N×48 kod, ad)]"""
    import numpy as np
    N = len(F); i = np.arange(N)[:, None]; x = np.arange(1, 49)[None, :]; bg = bag[:, None]; M = {"ilk sayı": pos == 1, "ilk 5": (pos > 0) & (pos < 6), "35 top": pos > 0}
    def ek(ad, k, f, m=None): k = np.broadcast_to(k, (N, 48)).astype(np.int16).copy(); k[np.broadcast_to(~m, (N, 48)) if m is not None else k < 0] = -1; k[:2000] = -1; return ad, k, f
    kay = lambda A: np.vstack([np.zeros((1, 48), A.dtype), A[:-1]])
    for ad, m in M.items():
        s = np.maximum.accumulate(np.where(m, i, -1), 0); s = np.vstack([np.full((1, 48), -1), s[:-1]]); y = np.where(s < 0, -1, i - s)
        E = {"ilk sayı": [1, 2, 3, 5, 10, 20, 35, 50, 75, 100, 150, 200, 300, 9999], "ilk 5": [1, 2, 3, 4, 5, 7, 10, 15, 20, 30, 40, 50, 70, 9999], "35 top": [1, 2, 3, 4, 5, 6, 7, 9999]}[ad]; yield ek(f"bekleme ({ad})", np.where(y < 0, -1, np.searchsorted(E, y, side="right") - 1), lambda k, E=E, ad=ad: f"{ad}: {E[k]}{'' if E[k + 1] == E[k] + 1 else '+' if E[k + 1] == 9999 else f'-{E[k + 1] - 1}'} turdur gelmiyor" if E[k] > 1 else f"{ad}: bir önceki turda geldi")
        c = np.vstack([np.zeros((1, 48), np.int32), np.cumsum(m, 0, dtype=np.int32)])
        for w in (10, 50, 200, 1000):
            b = np.maximum(np.arange(N) - w, 0); z = c[np.arange(N)] - c[b]; o = np.argsort(np.argsort(-(z + np.random.default_rng(w).random((N, 48)) * .5), 1), 1); yield ek("sıcak/soğuk", np.minimum(o // 4, 11), lambda k, w=w, ad=ad: f"son {w} turda {ad} sıklığında {k * 4 + 1}-{k * 4 + 4}. sıra{' (EN SICAK)' if k == 0 else ' (EN SOĞUK)' if k == 11 else ''}")
    d = np.maximum.accumulate(np.where(pos == 0, i, -1), 0); d = np.vstack([np.full((1, 48), -1), d[:-1]]); yield ek("üst üste içeride", np.minimum(i - 1 - d, 12), lambda k: f"{k}{'+' if k == 12 else ''} turdur üst üste 35'in içinde")
    p = kay(pos); yield ek("önceki sıradaki yeri", p, lambda k: f"önceki turda {k}. sırada çıktı" if k else "önceki turda çıkmadı", bg); f = np.r_[0, F[:-1, 0]][:, None]; yield ek("önceki ilk topa uzaklık", x - f + 48, lambda k: f"önceki ilk top {k - 48:+d}", bg); yield ek("önceki ilk topla ilişki", (x % 8 == f % 8) + 2 * (x % 10 == f % 10) + 4 * (x + f == 49), lambda k: " ".join(a for a, z in (("aynı renk", k & 1), ("aynı son rakam", k & 2), ("ayna (49-x)", k & 4)) if z) or "ilişkisiz", bg)
    T = F[:, :5].sum(1, dtype=np.int64); yield ek("önceki toplamdan türeyen", (np.r_[0, T[:-1]][:, None] % 48 - x) % 48, lambda k: f"(ilk 5 toplamı mod 48) - {k}", bg); q = np.vstack([np.zeros((2, 48), np.int8), pos[:-2]]); yield ek("son iki turda içeride/dışarıda", (p > 0) * 2 + (q > 0), lambda k: {0: "son iki turda DIŞARIDA", 1: "iki önce içeride, sonra dışarıda", 2: "iki önce dışarıda, sonra içeride", 3: "son iki turda içeride"}[k], bg)


def tara(F, t, rd, bag, zt, tam):
    import numpy as np
    A, Y, P, pos = hedefler(F); N = len(F); es = (np.arange(N) >= int(N * ESKI)).astype(np.int64); K = kosullar(F, pos, t, rd, bag, zt); R = []; V = P * (1 - P)
    for bas, k, ad in K:
        k = k.astype(np.int64); ok = np.nonzero(k >= 0)[0]; q = k[ok] * 2 + es[ok]; G = int(k.max()) + 1; n = np.bincount(q, minlength=2 * G).reshape(G, 2); iyi = np.nonzero((n.sum(1) >= EN_AZ) & (n[:, 0] >= EN_AZ * .4) & (n[:, 1] >= EN_AZ * .2))[0]
        if not len(iyi): continue
        o = np.argsort(q, kind="stable"); u, b = np.unique(q[o], return_index=True); S = np.zeros((2 * G, Y.shape[1]), np.float32); so = ok[o]
        for c0 in range(0, Y.shape[1], 55): S[u, c0:c0 + 55] = np.add.reduceat(Y[:, c0:c0 + 55][so].astype(np.float32), b, axis=0)
       ; S = S.reshape(G, 2, -1)[iyi]; n = n[iyi]; R.append((bas, [ad(int(g)) for g in iyi] if tam else len(iyi), n, S))
    n = np.concatenate([r[2] for r in R]).astype(float); S = np.concatenate([r[3] for r in R]); aile = np.repeat(np.arange(len(R)), [len(r[2]) for r in R]); E = n[:, :, None] * P; z = (S - E) / np.sqrt(n[:, :, None] * V); zt_ = (S - E).sum(1) / np.sqrt(n.sum(1)[:, None] * V); yet = E.sum(1) >= 5
    del K; H = []; puanlar = [np.zeros((N, 48), np.float32) for _ in range(2)]
    for j, ad in enumerate(HAV): H.append(Y[:, j * 48:(j + 1) * 48])
    SR = []
    for bas, k, ad in sayilar(F, pos, bag):
        ok = k >= 0; q = k.astype(np.int32) * 2 + es[:, None].astype(np.int32); G = int(k.max()) + 1; nn = np.bincount(q[ok], minlength=2 * G).reshape(G, 2); hh = np.stack([np.bincount(q[ok & h], minlength=2 * G).reshape(G, 2) for h in H], 2); SR.append((bas, None, ad, nn, hh))
        for j in (0, 1): p = P[j * 48]; w = np.log((hh[:, 0, j] + 200 * p) / ((nn[:, 0] + 200) * p)); puanlar[j] += np.r_[w, 0].astype(np.float32)[k]
    # birleşik motor: bütün sayı özelliklerinin eski dönemdeki sapmaları toplanır, yeni dönemde her turda en yüksek puanlı sayı seçilir
    motor = {}
    for j, ad in ((0, "ilk sayı"), (1, "ilk 5'te")):
        sec = puanlar[j].argmax(1); ix = np.nonzero(es == 1)[0]; motor[ad] = [int(H[0][ix, sec[ix]].sum()), int(H[1][ix, sec[ix]].sum()), len(ix)]
    sm = lambda nn, hh: [((hh[:, :, j] - nn * P[j * 48]) / np.sqrt(np.maximum(nn * P[j * 48] * (1 - P[j * 48]), 1e-9)), ((hh[:, :, j] - nn * P[j * 48]).sum(1)) / np.sqrt(np.maximum(nn.sum(1) * P[j * 48] * (1 - P[j * 48]), 1e-9))) for j in range(4)]
    sayi = [(bas, ad, nn, hh, sm(nn, hh)) for bas, _, ad, nn, hh in SR]; para = np.zeros(z.shape[::2], bool)
    for j, ad in enumerate(HAV[:3]):
        s = slice(j * 48, (j + 1) * 48); para[:, s] = (S[:, 0, s] * NET[ad] > n[:, :1]) & (S[:, 1, s] * NET[ad] > n[:, 1:]) & yet[:, s]
    return dict(A=A, P=P, bas=[r[0] for r in R], ad=[a for r in R for a in r[1]] if tam else None, n=n, S=S, aile=aile, z=z, zt=zt_, yet=yet, gec=(z[:, 0] >= 2) & (z[:, 1] >= 2) & yet, para=para, sayi=sayi, motor=motor)


def olcu(r):
    import numpy as np
    return dict(gec=int(r["gec"].sum()), para=int(r["para"].sum()), mx=float(np.where(r["yet"], r["zt"], 0).max()), ga=np.bincount(r["aile"], r["gec"].sum(1), len(r["bas"])), pa=np.bincount(r["aile"], r["para"].sum(1), len(r["bas"])),
                smx=max(float(np.where(nn.sum(1) >= 2000, np.abs(z[j][1]), 0).max()) for _, _, nn, _, z in r["sayi"] for j in range(4)), m=[r["motor"][k] for k in ("ilk sayı", "ilk 5'te")])


def makine(F, t, bag):
    """çekiliş gerçekten rastgele mi? genel sınavlar"""
    import numpy as np
    N = len(F); L = []; kk = lambda k2, sd: ((k2 / sd) ** (1 / 3) - (1 - 2 / (9 * sd))) / math.sqrt(2 / (9 * sd)); yor = lambda z, e=3.5: "ŞÜPHELİ, bakılmalı" if z > e else "normal"
    T = np.array([np.bincount(F[:, j], minlength=49)[1:] for j in range(35)]); z = np.array([kk(((T[j] - N / 48) ** 2 / (N / 48)).sum(), 47) for j in range(35)]); L.append(f"35 sıranın her birinde 48 sayının dağılımı: en bozuk {z.argmax() + 1}. sıra (z {z.max():+.1f}) → {yor(z.max())}")
    C_ = T[:5].sum(0); o = np.argsort(-C_); z = kk(((C_ - 5 * N / 48) ** 2 / (5 * N / 48)).sum() * 47 / 43, 47); L.append(f"ilk 5'te en sık: {', '.join(f'{i + 1} (%{100 * C_[i] / N:.2f})' for i in o[:5])} · en az: {', '.join(f'{i + 1} (%{100 * C_[i] / N:.2f})' for i in o[-4:])} · olması gereken %10.42 (z {z:+.1f}) → {yor(z)}")
    C_ = T[0]; o = np.argsort(-C_); z = kk(((C_ - N / 48) ** 2 / (N / 48)).sum(), 47); L.append(f"ilk top en sık: {', '.join(f'{i + 1} (%{100 * C_[i] / N:.2f})' for i in o[:5])} · olması gereken %2.08, kâr için %2.52 (z {z:+.1f}) → {yor(z)}")
    C_ = T.sum(0); o = np.argsort(-C_); z = kk(((C_ - 35 * N / 48) ** 2 / (35 * N / 48)).sum() * 47 / 13, 47); L.append(f"35 topun içinde en sık: {', '.join(f'{i + 1} (%{100 * C_[i] / N:.2f})' for i in o[:5])} · en az: {', '.join(f'{i + 1} (%{100 * C_[i] / N:.2f})' for i in o[-4:])} · olması gereken %72.92 (z {z:+.1f}) → {yor(z)}")
    X = np.zeros((N, 48), np.float32); X[np.arange(N)[:, None], F - 1] = 1; X -= 35 / 48; n2 = 1 << int(math.ceil(math.log2(2 * N))); ac = np.zeros(n2 // 2 + 1)
    for x in range(48): ac += np.abs(np.fft.rfft(X[:, x], n2)) ** 2
    ac = np.fft.irfft(ac, n2)[1:min(N // 2, 20000)]; g = np.arange(1, len(ac) + 1); z = ac / np.sqrt((N - g) * 48 ** 2 / 47 * (35 / 48 * 13 / 48) ** 2); j = int(np.abs(z).argmax()); L.append(f"bir çekiliş 1-{len(ac)} tur sonrakine benziyor mu: bir sonraki tur z {z[0]:+.1f}, en güçlüsü {j + 1} tur sonrası z {z[j]:+.1f} → {yor(abs(z[j]), 5)}")
    X[:] = 0; X[np.arange(N)[:, None], F[:, :5] - 1] = 1; X -= 5 / 48; ac = np.zeros(n2 // 2 + 1)
    for x in range(48): ac += np.abs(np.fft.rfft(X[:, x], n2)) ** 2
    ac = np.fft.irfft(ac, n2)[1:min(N // 2, 20000)]; z = ac / np.sqrt((N - g) * 48 ** 2 / 47 * (5 / 48 * 43 / 48) ** 2); j = int(np.abs(z).argmax()); L.append(f"ilk 5 tekrar ediyor mu: bir sonraki tur z {z[0]:+.1f}, en güçlüsü {j + 1} tur sonrası z {z[j]:+.1f} → {yor(abs(z[j]), 5)}")
    for k, ad in ((35, "tamamı aynı sırayla"), (5, "ilk 5'i aynı sırayla")):
        u, c = np.unique(F[:, :k], axis=0, return_counts=True); bek = N * (N - 1) / 2 / math.perm(48, k); L.append(f"{ad} tekrar eden çekiliş çifti: {int((c * (c - 1) // 2).sum())} (şansla beklenen {bek:.1f})")
    W = np.zeros((48, 48)); [np.add.at(W, (F[:, j] - 1, F[:, j + 1] - 1), 1) for j in range(34)]; e = N * 34 / (48 * 47); k2 = ((W - e) ** 2 / e)[~np.eye(48, dtype=bool)].sum(); z = kk(k2, 48 * 47 - 1); i, j = np.unravel_index(W.argmax(), W.shape); L.append(f"aynı çekilişte bir toptan sonra gelen top: en sık {i + 1}→{j + 1} ({int(W[i, j])} kez, beklenen {e:.0f}) (z {z:+.1f}) → {yor(z)}")
    ok = np.nonzero(bag)[0]; W = np.zeros((48, 48)); np.add.at(W, (F[ok - 1, 0] - 1, F[ok, 0] - 1), 1); e = len(ok) / 2304; z = kk(((W - e) ** 2 / e).sum(), 2303); i, j = np.unravel_index(W.argmax(), W.shape); L.append(f"önceki ilk top → sonraki ilk top: en sık {i + 1}→{j + 1} ({int(W[i, j])} kez, beklenen {e:.0f}) (z {z:+.1f}) → {yor(z)}"); return L


def rapor(F, t, bag, zt, r, M, Q, son):
    import numpy as np
    N = len(F); g = olcu(r); A, n, S, P = r["A"], r["n"], r["S"], r["P"]; i = len(Q); gun = lambda x: time.strftime("%d.%m.%Y", time.gmtime(x + 10800)); es = float(np.quantile([q["mx"] for q in Q], .95)) if i >= 5 else None
    L = [f"WINGO TAM TARAMA · {sa()} · {'BİTTİ' if son else 'SÜRÜYOR'}", f"{N} çekiliş ({gun(t.min())} - {gun(t.max())}) · art arda gelen {int(bag.sum())} · saati güvenilir {int(zt.sum())} · durum {len(n)} × sonuç {len(A)} = {len(n) * len(A)} deneme · karıştırma {i}", "", "1) MAKİNE RASTGELE Mİ?"] + ["  " + x for x in M] + ["", "2) BULUNANLAR GERÇEK Mİ, ŞANS MI?  (aynı tarama karıştırılmış çekilişlerde de yapıldı)"]
    if i >= 5:
        o = lambda k: (np.mean([q[k] for q in Q]), max(q[k] for q in Q), 100 * np.mean([q[k] >= g[k] for q in Q]))
        for k, ad in (("gec", "iki dönemde de normalden çok gelen"), ("para", "iki dönemde de vergiden sonra kârlı")): a, b, c = o(k); L.append(f"  {ad}: GERÇEK {g[k]} · karışıkta ortalama {a:.0f}, en çok {b} · karışıkların %{c:.0f}'i gerçeğe ulaştı ya da geçti")
        L.append(f"  en güçlü tek bulgu: gerçek {g['mx']:.1f} · güvenmek için gereken {es:.1f}"); q9 = float(np.quantile([q['smx'] for q in Q], .95)); L.append(f"  sıcak/soğuk/içeride/dışarıda tablolarında en güçlü: gerçek {g['smx']:.1f} · gereken {q9:.1f}"); L += ["", f"  {'başlık':30}{'gerçek':>8}{'karışık':>9}{'kârlı':>8}{'karışık':>9}"]; ai = np.array(r["bas"])
        for b in dict.fromkeys(r["bas"]): m = ai == b; L.append(f"  {b:30}{int(g['ga'][m].sum()):>8}{np.mean([q['ga'][m].sum() for q in Q]):>9.1f}{int(g['pa'][m].sum()):>8}{np.mean([q['pa'][m].sum() for q in Q]):>9.1f}")
    else: L.append("  Henüz ölçülüyor.")
    def sat(a, j): k = S[a, :, j]; m = n[a]; v = NET.get(A[j][0]) if j < 144 else None; return f"  {'★' if es and r['zt'][a, j] >= es else ' '} {r['ad'][a]} → {A[j][0]} {A[j][1]}: {int(k.sum())}/{int(m.sum())} %{100 * k.sum() / m.sum():.2f} (normali %{100 * P[j]:.2f}) · eski %{100 * k[0] / m[0]:.2f} yeni %{100 * k[1] / m[1]:.2f}" + (f" · vergili {100 * (k.sum() / m.sum() * v - 1):+.0f}%" if v else "") + f" · güç {r['zt'][a, j]:.1f}"
    def en(M_, ka): ix = np.argwhere(M_); ix = ix[np.argsort(-r["zt"][ix[:, 0], ix[:, 1]])][:ka] if len(ix) else []; return [sat(a, j) for a, j in ix] or ["  yok"]
    bol = lambda a, b: r["gec"] & ((np.arange(len(A)) >= a) & (np.arange(len(A)) < b))[None, :]; L += ["", "★ = şansla açıklanamayacak kadar güçlü. Yıldız yoksa güvenilmez.", "", "3) NE OLURSA NE GELİYOR: en güçlü 30"] + en(r["gec"], 30) + ["", "4) TEK SAYI BAHSİNDE KÂRLI GÖRÜNENLER (ilk sayı 45x, ilk 5 8x, son sayı 45x): en güçlü 30"] + en(r["para"], 30) + ["", "5) RENK, KÜÇÜK/BÜYÜK, TEK/ÇİFT, TOPLAM: en güçlü 25"] + en(bol(192, len(A)), 25)
    L += ["", "6) SICAK/SOĞUK, BEKLEME, İÇERİDE/DIŞARIDA (48 sayının hepsi birlikte; normali: ilk sayı %2.08, ilk 5 %10.42, 35'in içinde %72.92)", f"  {'durum':58}{'kaç kez':>10}{'ilk sayı':>10}{'ilk 5':>8}{'içeride':>9}{'en güçlü sapma':>16}"]
    for bas, ad, nn, hh, z in r["sayi"]:
        s = nn.sum(1); dolu = np.nonzero(s >= 2000)[0]; G = [max((z[j][1][k] for j in range(4)), key=abs) for k in dolu]; ix = range(len(dolu)) if len(dolu) <= 14 else sorted(np.argsort(-np.abs(G))[:8]); L.append(f" {bas}" + ("" if len(dolu) <= 14 else f" (en çok sapan 8 / {len(dolu)})"))
        for q in ix: k = dolu[q]; L.append(f"  {ad(int(k))[:58]:58}{int(s[k]):>10}{100 * hh[k, :, 0].sum() / s[k]:>9.2f}%{100 * hh[k, :, 1].sum() / s[k]:>7.2f}%{100 * hh[k, :, 3].sum() / s[k]:>8.2f}%{G[q]:>+16.1f}")
    L += ["", "7) HEPSİNİ BİRLEŞTİREN MOTOR (eski dönemden öğrenir, yeni dönemde her tur TEK sayı seçer, ilk sayı + ilk 5 birlikte oynanır)"]
    for k, ad in enumerate(("ilk sayıya göre seçen", "ilk 5'e göre seçen")):
        a, b, m = g["m"][k]; kar = 100 * ((a * NET["ilk sayı"] + b * NET["ilk 5'te"]) / (2 * m) - 1); w = [100 * ((q["m"][k][0] * NET["ilk sayı"] + q["m"][k][1] * NET["ilk 5'te"]) / (2 * q["m"][k][2]) - 1) for q in Q]; L.append(f"  {ad}: {m} tur · ilk sayı %{100 * a / m:.2f} · ilk 5 %{100 * b / m:.2f} ({m / max(b, 1):.1f} turda 1) · vergili {kar:+.1f}%" + (f" · karışıkta ortalama {np.mean(w):+.1f}%, en iyi {max(w):+.1f}%" if w else ""))
    L.append(f"  rastgele seçimde beklenen {100 * ((NET['ilk sayı'] / 48 + 5 * NET[chr(105) + 'lk 5' + chr(39) + 'te'] / 48) / 2 - 1):+.1f}%"); open(C + "/OZET.txt", "w", encoding="utf-8").write("\n".join(L) + "\n")


def calis():
    import numpy as np
    t0 = time.time(); hh, mm = map(int, (sys.argv[2] if len(sys.argv) > 2 else "08:00").split(":")); g = (t0 + 10800) // 86400 * 86400 - 10800; BIT = g + hh * 3600 + mm * 60; BIT += 86400 * (BIT < t0 + 300); BIT = min(BIT, t0 + float(os.environ.get("SURE", 1e9)))
    F, t, rd = yukle(); N = len(F); d = np.r_[0, np.diff(t)]; zt = np.r_[False, (d[1:] >= 90) & (d[1:] <= 900)]; rf = np.r_[0, np.diff(rd)]; bag = (rf == 1) | ((d >= 90) & (d <= 420)); bag[0] = False
    yaz(f"çekiliş {N} · art arda {int(bag.sum())} · saati güvenilir {int(zt.sum())} · iki çekiliş arası ortanca {np.median(d[1:]):.0f} sn"); M = makine(F, t, bag); r = tara(F, t, rd, bag, zt, True); a = olcu(r); rapor(F, t, bag, zt, r, M, [], False)
    yaz(f"ilk tarama bitti ({time.time() - t0:.0f} sn) · iki dönemde de normalden çok {a['gec']} · kârlı görünen {a['para']} · OZET.txt hazır, şans ölçümü sürüyor"); Q = []; rng = np.random.default_rng(1)
    while True:
        t1 = time.time(); q = olcu(tara(F[rng.permutation(N)], t, rd, bag, zt, False)); Q.append(q); sure = time.time() - t1; i = len(Q)
        if i == 5 or i % 20 == 0: rapor(F, t, bag, zt, r, M, Q, False); yaz(f"karıştırma {i} (tanesi {sure:.0f} sn) · çok gelen gerçek {a['gec']} / karışık {np.mean([x['gec'] for x in Q]):.0f} · kârlı {a['para']} / {np.mean([x['para'] for x in Q]):.0f}")
        if time.time() + sure > BIT or i >= 1500: break
    rapor(F, t, bag, zt, r, M, Q, True); yaz(f"BİTTİ · {i} karıştırma · {(time.time() - t0) / 60:.0f} dk · oku: cat /root/wingo_tarama/OZET.txt")


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "durum"
    if k == "calis":
        try: calis()
        except Exception as ex: yaz("HATA: " + repr(ex)[:300] + " | " + traceback.format_exc()[-500:].replace("\n", " / ")); raise
    elif k == "dur": subprocess.run(["systemctl", "stop", "wingo-tarama"]); print("durduruldu")
    else: {"baslat": baslat, "durum": durum}[k]()
