"""TAM TARAMA (01.01 kullanıcı isteği): eldeki bütün maçlar, bütün siteler — açılış, son oran, düşen/çıkan, birebir aynı oranlar; MS, ÇŞ, İY, İY/MS, alt/üst, KG, skor. Önce site site, sonra siteleri karşılaştırır.
SADECE OKUR (veritabanlarına yazmaz, bahis yok). Sonuçlar /root/tam_tarama/ : OZET.txt · KARSILASTIRMA.txt · siteler/*.txt · gruplar.csv.gz · ilerleme.txt
Şans payı: sonuçlar benzer maçlar arasında karıştırılıp aynı tarama sabaha kadar tekrar tekrar yapılır; gerçek sonuç, karışık sonuçların en iyisini geçmiyorsa "şansla da çıkar" denir.
  python3 tam_tarama.py baslat [08:00]   (geri planda)   ·   durum   ·   dur"""
import array, collections, csv, glob, gzip, json, math, os, re, sqlite3, subprocess, sys, time, traceback, unicodedata, zipfile
C = os.environ.get("CIKTI", "/root/tam_tarama"); KOK = os.environ.get("K", "/root/Volkano-Sinyal"); D = KOK + "/data/"
sys.path.insert(0, C + "/lib")
VERGI, MIN_BANT, MIN_TEK, MIN_DEG, MIN_UC = .12, 60, 30, 20, 15
sa = lambda: time.strftime("%d.%m %H:%M", time.gmtime(time.time() + 10800))


def yaz(s):
    print(sa(), s, flush=True)
    with open(C + "/ilerleme.txt", "a") as f: f.write(f"{sa()} {s}\n")


def baslat():
    bit = sys.argv[2] if len(sys.argv) > 2 else "08:00"; os.makedirs(C + "/siteler", exist_ok=True); open(C + "/ilerleme.txt", "w").close()
    try: import numpy
    except ImportError:
        print("numpy yükleniyor (sadece bu klasöre)...", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", C + "/lib", "--break-system-packages", "numpy"]); r = subprocess.run([sys.executable, "-c", f"import sys;sys.path.insert(0,'{C}/lib');import numpy;print(numpy.__version__)"], capture_output=True, text=True)
        if r.returncode: sys.exit("numpy kurulamadı, hiçbir şey başlamadı:\n" + r.stderr[-300:])
    bos = int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())[1]) // 1024; print(f"boş bellek {bos} MB")
    if bos < 1100: sys.exit("DUR: boş bellek az, botu ve SAHA'yı riske atmamak için başlatmadım. Bu satırı bana at.")
    subprocess.run(["systemctl", "stop", "tam-tarama"], capture_output=True); subprocess.run(["systemctl", "reset-failed", "tam-tarama"], capture_output=True)
    r = subprocess.run(["systemd-run", "--unit=tam-tarama", "-p", "Nice=19", "-p", "CPUWeight=10", "-p", "IOSchedulingClass=idle", "-p", "MemoryMax=1500M", "-E", "OMP_NUM_THREADS=1", "-E", "OPENBLAS_NUM_THREADS=1", sys.executable, "-u", os.path.abspath(__file__), "calis", bit], capture_output=True, text=True)
    if r.returncode: sys.exit("başlatılamadı: " + r.stderr[-300:])
    print(f"BAŞLADI, geri planda {bit}'a kadar çalışacak. Termux'u kapatabilirsin. İlk 60 saniye:", flush=True); time.sleep(60); durum()


def durum():
    a = subprocess.run(["systemctl", "is-active", "tam-tarama"], capture_output=True, text=True).stdout.strip()
    print("çalışıyor" if a == "active" else "çalışmıyor (bitti ya da durdu)"); print("".join(open(C + "/ilerleme.txt").readlines()[-8:]))
    if a != "active": print(subprocess.run(["journalctl", "-u", "tam-tarama", "-n", "6", "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout[-900:])


# ------------------------------------------------------------------ veri
def yukle():
    import numpy as np
    ro = lambda p: sqlite3.connect(f"file:{D}{p}?mode=ro", uri=True, timeout=120)
    sayi = lambda x: [float(v) for v in x[:3]] if x and len(x) >= 3 and all(isinstance(v, (int, float)) and v > 1 for v in x[:3]) else None
    c = ro("nowgoal.db"); kol = {x[1] for x in c.execute("PRAGMA table_info(ng_match)")}; al = lambda k: k if k in kol else "NULL"
    R, SITE, HM = [], collections.Counter(), collections.defaultdict(lambda: array.array('d')); BOS = [math.nan] * 3
    for mid, h, a, ko, o_js, mk, vj, fh, fa, ih, ia, ou in c.execute(f"SELECT mid, {al('home')}, {al('away')}, {al('kickoff_utc')}, {al('odds_json')}, {al('market_json')}, {al('volkano_json')}, ft_h, ft_a, {al('ht_h')}, {al('ht_a')}, {al('ou_kapanis')} FROM ng_match WHERE ft_h IS NOT NULL AND ft_a IS NOT NULL"):
        try:
            of = json.loads(o_js) if o_js else None
            if not (of and of.get("watch")): of = (json.loads(mk) or {}).get("odds") if mk else None
            W = {}
            for b, x in ((of or {}).get("watch") or {}).items():
                o, q = sayi(x.get("o")), sayi(x.get("c"))
                if q and .94 < sum(1 / v for v in q) < 1.45 and (not o or .94 < sum(1 / v for v in o) < 1.45): W[b] = (o, q); SITE[b] += 1
            if not W: continue
            v = sayi((json.loads(vj) or {}).get("odds")) if vj else None
            if v and .94 < sum(1 / z for z in v) < 1.45: W["Volkano"] = (None, v); SITE["Volkano"] += 1
            t = time.mktime(time.strptime(str(ko)[:16].replace("T", " "), "%Y-%m-%d %H:%M")) if ko else 0
            fh, fa = int(fh), int(fa); no = len(R); R.append((t, mid, h, a, no, fh, fa, ih, ia, ou if isinstance(ou, (int, float)) else None))
            for b, (o, q) in W.items(): HM[b].extend([no, *(o or BOS), *q])
        except (TypeError, ValueError, AttributeError): continue
    c.close(); R.sort(key=lambda r: r[0]); N = len(R); yaz(f"okunan maç {N}, site {len(SITE)}")
    # ilk yarı: önce nowgoal, yoksa desen/iddaa skor kayıtları (saat + takım adı + maç skoru tutmalı)
    f = lambda s: frozenset(w for w in re.sub("[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", str(s).lower().replace("ı", "i")).encode("ascii", "ignore").decode()).split() if len(w) > 3); H = collections.defaultdict(list)
    try:
        for ko, e, d, iy, sk in ro("desen.db").execute("SELECT ko, ev, dep, iy, skor FROM mac WHERE iy IS NOT NULL AND skor IS NOT NULL"):
            m, s = re.findall(r"\d+", iy), re.findall(r"\d+", sk)
            if len(m) > 1 and len(s) > 1: H[time.mktime(time.strptime(ko[:16].replace("T", " "), "%Y-%m-%d %H:%M"))].append((f(e), f(d), int(m[0]), int(m[1]), int(s[0]), int(s[1])))
    except Exception as ex: yaz(f"desen.db atlandı: {str(ex)[:60]}")
    try:
        for e, d, bs, ie, id_, h, a in ro("iddaa_skor.db").execute("SELECT ev_ad, dep_ad, baslama, iy_ev, iy_dep, ev, dep FROM s WHERE iy_ev IS NOT NULL AND ev IS NOT NULL AND durum='6'"):
            t = float(bs); H[time.mktime(time.gmtime(t))].append((f(e), f(d), ie, id_, h, a))
    except Exception as ex: yaz(f"iddaa_skor.db atlandı: {str(ex)[:60]}")
    IY = np.full((N, 2), np.nan)
    for i, r in enumerate(R):
        x = (r[7], r[8]) if r[7] is not None and r[8] is not None else None
        if x is None and r[0] in H:
            e, d = f(r[2]), f(r[3]); z = {q[2:4] for q in H[r[0]] if q[0] & e and q[1] & d and q[4:6] == (r[5], r[6])}; x = z.pop() if len(z) == 1 else None
        if x and x[0] <= r[5] and x[1] <= r[6]: IY[i] = x
    ad = [s for s, n in SITE.most_common() if n >= 300]; O = {s: (np.full((N, 3), np.nan), np.full((N, 3), np.nan)) for s in ad}
    yeni = np.empty(N, np.int64); yeni[[r[4] for r in R]] = np.arange(N)
    for s in ad: M = np.array(HM[s]).reshape(-1, 7); i = yeni[M[:, 0].astype(int)]; O[s][0][i] = M[:, 1:4]; O[s][1][i] = M[:, 4:]
    HM.clear()
    # Volkano'nun diğer pazarları
    V = {}
    for p in sorted(glob.glob(D + "oto_tahmin/*_volkano.json")):
        try: V.update({int(m): x for m, x in json.load(open(p)).items()})
        except Exception: pass
    return dict(N=N, mid=np.array([r[1] for r in R]), t=np.array([r[0] for r in R]), ms=np.array([r[5:7] for r in R]), iy=IY, ou=np.array([r[9] if r[9] else np.nan for r in R], float), O=O, site=ad, V=V)


def sonuclar(X):
    """-> adlar, Y (N×K, bilinmeyen NaN), Volkano oranı (N×K)"""
    import numpy as np
    h, a = X["ms"].T; g = h + a; N = X["N"]; ih, ia = X["iy"].T; var = ~np.isnan(ih); ig = ih + ia; A, Y, K = [], [], []
    def ek(ad, y, yol=None, iy=False):
        y = y.astype(float)
        if iy: y[~var] = np.nan
        A.append(ad); Y.append(y); K.append(yol)
    m = {"1": h > a, "X": h == a, "2": h < a}; i = {"1": ih > ia, "X": ih == ia, "2": ih < ia}
    for k in "1X2": ek("MS " + k, m[k], ("MS", "1X2".index(k)))
    ek("ÇŞ 1X", h >= a); ek("ÇŞ X2", h <= a); ek("ÇŞ 12", h != a)
    for l in (1.5, 2.5, 3.5): ek(f"Üst {l}", g > l, ("18", str(l), "over")); ek(f"Alt {l}", g < l, ("18", str(l), "under"))
    ek("KG var", (h > 0) & (a > 0)); ek("KG yok", (h == 0) | (a == 0))
    for k in "1X2": ek("İY " + k, i[k], ("60", k), True)
    for l in (.5, 1.5): ek(f"İY Üst {l}", ig > l, ("68", str(l), "over"), True); ek(f"İY Alt {l}", ig < l, ("68", str(l), "under"), True)
    for p in "1X2":
        for q in "1X2": ek(f"İY/MS {p}/{q}", i[p] & m[q], ("47", f"{p}/{q}"), True)
    for s in ((0, 0), (1, 0), (0, 1), (1, 1), (2, 0), (0, 2), (2, 1), (1, 2), (2, 2), (3, 0), (0, 3), (3, 1), (1, 3)): ek(f"Skor {s[0]}-{s[1]}", (h == s[0]) & (a == s[1]))
    VO = np.full((N, len(A)), np.nan); mv = X["O"].get("Volkano")
    for j, yol in enumerate(K):
        if yol and yol[0] == "MS":
            if mv is not None: VO[:, j] = mv[1][:, yol[1]]
        elif yol:
            for n_, mid in enumerate(X["mid"]):
                x = X["V"].get(int(mid))
                for q in yol: x = x.get(q) if isinstance(x, dict) else None
                if isinstance(x, (int, float)) and x > 1: VO[n_, j] = x
    return A, np.array(Y).T, VO


def ortak(X):
    """sitelerin ortanca oranından marjsız ihtimal: açılış ve son"""
    import numpy as np, warnings
    warnings.simplefilter("ignore"); R = []
    for w in (0, 1):
        T = np.array([X["O"][s][w] for s in X["site"] if s not in ("Volkano", "iddaa")]); P = 1 / T; P /= P.sum(2, keepdims=True); m = np.nanmedian(P, 0); m /= m.sum(1, keepdims=True); R.append(m); X["ns"] = (~np.isnan(T[:, :, 0])).sum(0)
    R[0] = np.where(np.isnan(R[0]), R[1], R[0]); bos = np.isnan(R[1][:, 0]); X["bos"] = bos; R = [np.where(np.isnan(r), 1 / 3, r) for r in R]; return R


def beklenen(X, Y, P, vu):
    """her sonuç için, son oranlara göre 'normalde kaç' (lojistik uyum: marjsız ihtimaller + gol çizgisi + Volkano 2.5 üst oranı)"""
    import numpy as np
    p = np.clip(P, .003, .995); l = np.log(p[:, 0] / p[:, 2]); x = np.log(p[:, 1] / (1 - p[:, 1])); u = X["ou"] - 2.6; y0 = np.isnan(u); u = np.where(y0, 0, u); w0 = np.isnan(vu); w = np.where(w0, 0, 1 / np.where(w0, 2, vu) - .5)
    F = np.c_[np.ones(len(l)), l, x, l * l, np.abs(l), l * x, x * x, l ** 3, u, y0, u * u, u * np.abs(l), u * l, w, w0, w * w]; F[:, 1:] = (F[:, 1:] - F[:, 1:].mean(0)) / (F[:, 1:].std(0) + 1e-9); E = np.zeros_like(Y)
    for j in range(Y.shape[1]):
        ok = ~np.isnan(Y[:, j]) & ~X["bos"]; f, y, b = F[ok], Y[ok, j], np.zeros(F.shape[1]); b[0] = math.log(max(y.mean(), 1e-4) / (1 - min(y.mean(), .9999)))
        for _ in range(12):
            q = 1 / (1 + np.exp(-np.clip(f @ b, -30, 30))); g = f.T @ (y - q) - 1e-2 * np.r_[0, b[1:]]; H = (f * (q * (1 - q))[:, None]).T @ f + 1e-2 * np.eye(len(b)); s = np.linalg.solve(H, g); b += s
            if abs(s).max() < 1e-6: break
        E[:, j] = 1 / (1 + np.exp(-np.clip(F @ b, -30, 30)))
    return np.clip(E, 1e-4, .9999)


# ------------------------------------------------------------------ gruplar
BANT = [1, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3, 1.35, 1.4, 1.45, 1.5, 1.6, 1.7, 1.8, 1.9, 2, 2.1, 2.2, 2.35, 2.5, 2.75, 3, 3.25, 3.5, 3.75, 4, 4.5, 5, 6, 7, 8, 10, 13, 17, 25, 999]
DEG = [-.99, -.3, -.2, -.15, -.1, -.07, -.05, -.03, -.01, .01, .03, .05, .07, .1, .15, .2, .3, 99]
FB = [1, 1.2, 1.35, 1.5, 1.7, 1.9, 2.1, 2.4, 99]
yz = lambda x: f"%{100 * x:+.0f}"
def ba(L, i, yuzde=False):
    if not yuzde: return f"{L[i]:.2f}+" if i == len(L) - 2 else f"{L[i]:.2f}-{L[i + 1] - .01:.2f}"
    return f"{yz(L[i])} altı" if False else (f"%{-100 * L[i + 1]:.0f}+ düştü" if i == 0 else f"%{100 * L[i]:.0f}+ çıktı" if i == len(L) - 2 else "aynı kaldı (±%1)" if L[i] < 0 < L[i + 1] else f"%{-100 * L[i + 1]:.0f}-{-100 * L[i]:.0f} düştü" if L[i] < 0 else f"%{100 * L[i]:.0f}-{100 * L[i + 1]:.0f} çıktı")


class Gruplar:
    """bütün gruplar: her 'anahtar' maç başına tek grup numarası verir"""
    def __init__(s, X, esk):
        s.X, s.esk, s.K = X, esk, []
    def ekle(s, site, aile, kod, adf, enaz):
        import numpy as np
        kod = np.where(s.X["bos"], -1, kod); ok = kod >= 0
        if not ok.any(): return
        u, inv, n = np.unique(kod[ok], return_inverse=True, return_counts=True); e = np.bincount(inv, weights=s.esk[ok], minlength=len(u)); iyi = (n >= enaz) & (e >= enaz / 4) & (n - e >= enaz / 5)
        if not iyi.any(): return
        yeni = np.cumsum(iyi) - 1; k = np.full(len(kod), -1, np.int32); k[ok] = np.where(iyi[inv], yeni[inv], -1); s.K.append((site, aile, k.astype(np.int16) if len(u) < 32000 else k, [adf(int(q)) for q in u[iyi]], n[iyi]))


def kur(X, P, esk):
    import numpy as np
    G = Gruplar(X, esk); dig = lambda v, L: np.where(np.isnan(v), -1, np.digitize(np.nan_to_num(v, nan=1), L) - 1); yuv = lambda v: np.where(np.isnan(v), -1, np.round(np.nan_to_num(v) * 100)).astype(np.int64)
    fav = lambda T: np.where(T[:, 0] <= T[:, 2], 0, 2); al = lambda T, y: np.take_along_axis(T, y[:, None], 1)[:, 0]
    for si in X["site"]:
        o, q = X["O"][si]
        for w, T, ad in ((0, o, "açılış"), (1, q, "son")):
            if np.isnan(T[:, 0]).all(): continue
            for y in range(3):
                G.ekle(si, f"{ad} bandı", dig(T[:, y], BANT), lambda k, y=y, ad=ad: f"{ad} {'1X2'[y]} {ba(BANT, k)}", MIN_BANT)
                G.ekle(si, f"birebir {ad}", yuv(T[:, y]), lambda k, y=y, ad=ad: f"{ad} {'1X2'[y]}={k / 100:.2f}", MIN_TEK)
            a, b, c = yuv(T[:, 0]), yuv(T[:, 1]), yuv(T[:, 2]); G.ekle(si, f"birebir üçlü {ad}", np.where(a < 0, -1, a * 10 ** 10 + b * 10 ** 5 + c), lambda k, ad=ad: f"{ad} {k // 10 ** 10 / 100:.2f}/{k // 10 ** 5 % 10 ** 5 / 100:.2f}/{k % 10 ** 5 / 100:.2f}", MIN_UC)
        if np.isnan(o[:, 0]).all(): continue
        d = q / o - 1; f = fav(np.nan_to_num(o, nan=9)); fo = al(o, f); fd = al(d, f); u = 2 - f; fb = dig(fo, FB)
        for y in range(3): G.ekle(si, "değişim", dig(d[:, y], DEG), lambda k, y=y: f"{'1X2'[y]} oranı {ba(DEG, k, True)}", MIN_BANT)
        dd = dig(fd, DEG); G.ekle(si, "favori bandı × değişim", np.where((fb < 0) | (dd < 0), -1, f * 10 ** 4 + fb * 100 + dd), lambda k: f"favori {'ev' if k < 10 ** 4 else 'deplasman'} {ba(FB, k % 10 ** 4 // 100)}, oranı {ba(DEG, k % 100, True)}", MIN_BANT)
        for y in range(3): G.ekle(si, "birebir değişim", np.where(np.isnan(d[:, y]), -1, yuv(o[:, y]) * 10 ** 5 + yuv(q[:, y])), lambda k, y=y: f"{'1X2'[y]} {k // 10 ** 5 / 100:.2f}->{k % 10 ** 5 / 100:.2f}", MIN_DEG)
        yon = np.where(np.isnan(d), 0, np.where(d < -.01, 1, np.where(d > .01, 2, 0))); G.ekle(si, "üç oranın yönü", np.where(np.isnan(d[:, 0]), -1, yon[:, 0] * 9 + yon[:, 1] * 3 + yon[:, 2]), lambda k: " ".join(f"{'1X2'[i]}{'=↓↑'[v]}" for i, v in enumerate((k // 9, k // 3 % 3, k % 3))), MIN_BANT)
    # karşılaştırma
    S = [s for s in X["site"]]; PS = {}
    for si in S:
        L = []
        for w in (0, 1): t = 1 / X["O"][si][w]; L.append(t / t.sum(1, keepdims=True))
        PS[si] = L
    FARK = [-9, -.08, -.05, -.03, -.02, -.01, .01, .02, .03, .05, .08, 9]
    fa = lambda k: f"{-100 * FARK[k + 1]:.0f}+ puan az" if k == 0 else f"{100 * FARK[k]:.0f}+ puan çok" if k == len(FARK) - 2 else "aynı" if FARK[k] < 0 < FARK[k + 1] else f"{-100 * FARK[k + 1]:.0f}-{-100 * FARK[k]:.0f} puan az" if FARK[k] < 0 else f"{100 * FARK[k]:.0f}-{100 * FARK[k + 1]:.0f} puan çok"
    for si in S:
        for w, ad in ((0, "açılışta"), (1, "son oranda")):
            z = PS[si][w] - P[w]
            for y in range(3): G.ekle(si, "piyasadan ayrılma", dig(z[:, y], FARK), lambda k, y=y, ad=ad: f"{ad} {'1X2'[y]} ihtimalini piyasadan {fa(k)} görmüş", MIN_BANT)
        if np.isnan(PS[si][0][:, 0]).all(): continue
        m = P[1] - P[0]; z = PS[si][1] - PS[si][0]
        for y in range(3):
            k = np.where(np.isnan(z[:, y]), -1, np.where((np.abs(m[:, y]) < .01) & (z[:, y] > .02), 0, np.where((np.abs(m[:, y]) < .01) & (z[:, y] < -.02), 1, np.where((np.abs(z[:, y]) < .005) & (m[:, y] > .02), 2, np.where((np.abs(z[:, y]) < .005) & (m[:, y] < -.02), 3, -1)))))
            G.ekle(si, "tek başına hareket", k, lambda k, y=y: ("sadece bu site {}'e döndü, piyasa durdu", "sadece bu site {}'den kaçtı, piyasa durdu", "piyasa {}'e döndü, bu site durdu", "piyasa {}'den kaçtı, bu site durdu")[k].format("1X2"[y]), MIN_BANT)
    for i, a in enumerate(S):
        for b in S[i + 1:]:
            if np.isnan(PS[a][0][:, 0]).all() or np.isnan(PS[b][0][:, 0]).all(): continue
            x, z = PS[a][1] - PS[a][0], PS[b][1] - PS[b][0]
            for y in (0, 2):
                k = np.where(np.isnan(x[:, y]) | np.isnan(z[:, y]), -1, np.where((x[:, y] > .015) & (z[:, y] < -.005), 0, np.where((x[:, y] < -.005) & (z[:, y] > .015), 1, -1)))
                G.ekle(f"{a} ~ {b}", "iki site ters yönde", k, lambda k, y=y, a=a, b=b: f"{(a, b)[k]} {'1X2'[y]}'e döndü, {(b, a)[k]} ters gitti", MIN_TEK)
    pay = np.zeros(X["N"]); say = np.zeros(X["N"])
    f = np.where(P[0][:, 0] >= P[0][:, 2], 0, 2)
    for si in S:
        d = np.take_along_axis(X["O"][si][1] / X["O"][si][0] - 1, f[:, None], 1)[:, 0]; v = ~np.isnan(d); say += v; pay += np.where(v & (d < -.01), 1, 0)
    k = np.where(say < 8, -1, np.minimum(pay / np.maximum(say, 1) * 10, 9.99).astype(int)); fb = np.digitize(np.take_along_axis(P[0], f[:, None], 1)[:, 0], [0, .4, .5, .6, .7, .8, 1.01]) - 1
    G.ekle("Bütün siteler", "kaç site düşürdü", np.where(k < 0, -1, fb * 10 + k), lambda q: f"favori şansı {('%40 altı', '%40-50', '%50-60', '%60-70', '%70-80', '%80 üstü')[q // 10]}, sitelerin %{q % 10 * 10}-{q % 10 * 10 + 10}'u favoriyi düşürmüş", MIN_BANT)
    return G


# ------------------------------------------------------------------ tarama
def topla(G, A, esk, h):
    """her grup için A'nın eski/yeni yarı toplamı"""
    import numpy as np
    R = np.empty((sum(len(k[3]) for k in G.K), 2, A.shape[1])); b = 0; ye = (~esk).astype(np.int32)
    for si, ai, k, ad, n in G.K:
        ok = np.nonzero(k >= 0)[0]; q = k[ok].astype(np.int32) * 2 + ye[ok]; B = A[ok]; m = len(ad)
        for j in range(A.shape[1]): R[b:b + m, :, j] = np.bincount(q, weights=B[:, j], minlength=2 * m).reshape(m, 2)
        b += m
    return R


def karistir(rng, P, var, gol):
    """benzer maçların (1 ve X ihtimali ile gol beklentisi yakın) sonuçlarını kendi aralarında karıştırır"""
    import numpy as np
    s = np.empty(len(P), np.int64)
    for v in (True, False):
        i = np.nonzero(var == v)[0]
        if not len(i): continue
        sira = lambda *k: np.lexsort(k); a1 = np.empty(len(i), np.int64); a1[np.argsort(P[i, 0] + rng.normal(0, .003, len(i)))] = np.arange(len(i)); a1 //= 600
        o = sira(P[i, 1] + rng.normal(0, .002, len(i)), a1); a2 = np.empty(len(i), np.int64); a2[o] = np.arange(len(i)) // 100
        o = i[sira(gol[i] + rng.normal(0, .003, len(i)), a2)]; blok = np.arange(len(o)) // 12; s[o] = o[sira(rng.random(len(o)), blok)]
    return s


def calis():
    import numpy as np
    t0 = time.time(); hh, mm = map(int, (sys.argv[2] if len(sys.argv) > 2 else "08:00").split(":")); g = (t0 + 10800) // 86400 * 86400 - 10800; BIT = g + hh * 3600 + mm * 60; BIT += 86400 * (BIT < t0 + 300); BIT = min(BIT, t0 + float(os.environ.get("SURE", 1e9)))
    X = yukle(); AD, Y, VO = sonuclar(X); P = ortak(X); E = beklenen(X, Y, P[1], VO[:, AD.index('Üst 2.5')]); N = X["N"]; esk = np.arange(N) < int(N * .6); X["esk"] = esk
    yaz(f"site {len(X['site'])} · ilk yarısı bilinen {int((~np.isnan(X['iy'][:, 0])).sum())} · Volkano MS oranı {int((~np.isnan(VO[:, 0])).sum())} · Volkano 2.5 üst oranı {int((~np.isnan(VO[:, AD.index('Üst 2.5')])).sum())}")
    G = kur(X, P, esk); say = sum(len(k[3]) for k in G.K); yaz(f"grup {say} · {len(G.K)} başlık · denenen grup × sonuç {say * len(AD)}")
    var = ~np.isnan(Y); Y0 = np.where(var, Y, 0); E0 = np.where(var, E, 0); Vr = E0 * (1 - E0); K = len(AD); kz = np.where(np.isnan(VO), 0, (VO - 1) * (1 - VERGI)); vo = ~np.isnan(VO) & var
    kar = lambda Yy: np.where(vo, np.where(Yy > .5, kz, -1), 0)
    S1 = topla(G, np.c_[var, Y0, E0, Vr], esk, 0); n, y, e, v = (S1[:, :, i * K:(i + 1) * K] for i in range(4)); S2 = topla(G, np.c_[vo, kar(Y0), np.where(vo, E0 * (1 - E0) * (kz + 1) ** 2, 0)], esk, 0); vn, vk, vv = (S2[:, :, i * K:(i + 1) * K] for i in range(3))
    olc = lambda yy: (yy - e) / np.sqrt(np.maximum(v, .25)); zt = lambda yy: (yy - e).sum(1) / np.sqrt(np.maximum(v.sum(1), .25)); yeter = (e.sum(1) >= 3) | (y.sum(1) >= 6)
    zm = lambda kk: kk.sum(1) / np.sqrt(np.maximum(vv.sum(1), 1e-9)); vyet = (vn[:, 0] >= 25) & (vn[:, 1] >= 15) & (vn.sum(1) >= 60)
    def gecen(yy):
        z = olc(yy); return (z[:, 0] >= 2) & (z[:, 1] >= 2) & (e.sum(1) >= 3)
    bb = np.array([b.startswith('birebir') for si, b, k, ad, _ in G.K for _a in ad]); T3, E3 = n.sum(1)[:, :3], e.sum(1)[:, :3]
    def hic(yy): q = yy.sum(1)[:, :3]; return int((((q == 0) & (E3 >= .03 * T3)) & (T3 >= 20) & bb[:, None]).sum())
    ha = []; hg = hic(y)
    def para(kk): return vyet & (kk[:, 0] > 0) & (kk[:, 1] > 0) & (zm(kk) >= 2)
    Z, ZT = olc(y), zt(y); Zp = zm(vk); g1, p1 = gecen(y), para(vk); grup = [(si, ai, a) for si, ai, k, ad, _ in G.K for a in ad]; aile = np.array([b for _, b, _ in grup]); ail = sorted(set(aile)); gmax, pmax = [], []; ga, pa = [], []
    uy = np.where((e.sum(1) >= 3), ZT, -9); up = np.where(vyet, Zp, -9)
    yaz(f"ilk tarama bitti ({(time.time() - t0) / 60:.0f} dk) · iki dönemde de normalden çok: {int(g1.sum())} · Volkano'da iki dönemde de kârlı: {int(p1.sum())}")
    dosyala(X, P, AD, Y, E, VO, G, grup, n, y, e, Z, ZT, vn, vk, Zp, g1, p1); sakla = dict(AD=AD, grup=grup, aile=aile, ail=ail, n=n, y=y, e=e, Z=Z, ZT=ZT, vn=vn, vk=vk, Zp=Zp, g1=g1, p1=p1, uy=uy, up=up, hg=hg, ha=ha)
    ozet(X, sakla, gmax, pmax, ga, pa, False); yaz("OZET.txt ve site dosyaları hazır (ilk hali). Şimdi şans payı ölçülüyor, sabaha kadar sürer."); rng = np.random.default_rng(1); hv = ~np.isnan(X["iy"][:, 0]); i = 0
    while True:
        t1 = time.time(); s = karistir(rng, P[1], hv, E[:, AD.index('Üst 2.5')]); yk = Y0[s]      # benzer maçın sonucu
        yy = topla(G, yk, esk, 0); z = zt(yy); gmax.append(float(np.where(e.sum(1) >= 3, z, -9).max())); q = gecen(yy); ga.append([int(q[aile == a].sum()) for a in ail]); ha.append(hic(yy)); sakla['ha'] = ha
        kk = topla(G, kar(yk), esk, 0); pmax.append(float(np.where(vyet, zm(kk), -9).max())); q = para(kk); pa.append([int(q[aile == a].sum()) for a in ail]); i += 1; sure = time.time() - t1
        if i in (3, 10) or i % 25 == 0: ozet(X, sakla, gmax, pmax, ga, pa, False); yaz(f"karıştırma {i} (tanesi {sure:.0f} sn) · gerçek {int(g1.sum())} / şansla ortalama {np.mean([sum(q) for q in ga]):.0f} · para {int(p1.sum())} / {np.mean([sum(q) for q in pa]):.0f}")
        if time.time() + sure > BIT or i >= 2000: break
    ozet(X, sakla, gmax, pmax, ga, pa, True); paketle(); yaz(f"BİTTİ · {i} karıştırma · {(time.time() - t0) / 60:.0f} dk · oku: cat /root/tam_tarama/OZET.txt")


# ------------------------------------------------------------------ raporlar
def tablo_satiri(ix, k, Y, E, AD, j):
    import numpy as np
    q = Y[k][:, j]; v = ~np.isnan(q); return (100 * q[v].mean(), 100 * E[k][v, j].mean(), int(v.sum())) if v.any() else (float("nan"), float("nan"), 0)


def dosyala(X, P, AD, Y, E, VO, G, grup, n, y, e, Z, ZT, vn, vk, Zp, g1, p1):
    import numpy as np
    J = {a: i for i, a in enumerate(AD)}; ofs = 0; BL = collections.defaultdict(list); T = n.sum(1); YT = y.sum(1); ET = e.sum(1)
    for si, ai, k, ad, nn in G.K: BL[si].append((ai, ofs, ad)); ofs += len(ad)
    pc = lambda i, a: f"{100 * YT[i, J[a]] / T[i, J[a]]:4.0f}" if T[i, J[a]] >= 8 else "   -"
    pb = lambda i, a: f"{100 * YT[i, J[a]] / T[i, J[a]]:3.0f}({100 * ET[i, J[a]] / T[i, J[a]]:.0f})" if T[i, J[a]] >= 8 else "   -"
    sk = [a for a in AD if a.startswith("Skor")]; im = [a for a in AD if a.startswith("İY/MS")]
    def coklar(i, L, ka): L = sorted((a for a in L if T[i, J[a]] >= 15), key=lambda a: -YT[i, J[a]] / T[i, J[a]])[:ka]; return " ".join(f"{a.split()[-1]} %{100 * YT[i, J[a]] / T[i, J[a]]:.0f}" for a in L)
    bas = f"{'':30}{'maç':>5} |{'1':>8}{'X':>8}{'2':>8} |{'İY1':>4}{'İYX':>4}{'İY2':>4} |{'Ü1.5':>5}{'Ü2.5':>5}{'Ü3.5':>5}{'KG':>4} | en çok skor | en çok İY/MS"
    def sat(i, a): return f"{a[:30]:30}{int(T[i, 0]):>5} |{pb(i, 'MS 1'):>8}{pb(i, 'MS X'):>8}{pb(i, 'MS 2'):>8} |{pc(i, 'İY 1')}{pc(i, 'İY X')}{pc(i, 'İY 2')} | {pc(i, 'Üst 1.5')} {pc(i, 'Üst 2.5')} {pc(i, 'Üst 3.5')}{pc(i, 'KG var')} | {coklar(i, sk, 3)} | {coklar(i, im, 2)}"
    def sapma(I, ka, yalniz=True):
        S = []
        for i in I:
            for j in np.nonzero(g1[i] if yalniz else ZT[i] >= 3)[0]: S.append((ZT[i, j], i, j))
        S.sort(reverse=True); return [f"  {grup[i][2]:44} {AD[j]:13} {int(YT[i, j])}/{int(T[i, j])} %{100 * YT[i, j] / T[i, j]:.0f} (normali %{100 * ET[i, j] / T[i, j]:.0f}) · eski %{100 * y[i, 0, j] / max(n[i, 0, j], 1):.0f} yeni %{100 * y[i, 1, j] / max(n[i, 1, j], 1):.0f} · güç {z:.1f}" for z, i, j in S[:ka]], len(S)
    lg = lambda p, r: -np.log(np.clip(p[np.arange(len(r)), r], 1e-6, 1)); r = np.where(X["ms"][:, 0] > X["ms"][:, 1], 0, np.where(X["ms"][:, 0] == X["ms"][:, 1], 1, 2)); KS = []
    for si in X["site"]:
        o, q = X["O"][si]; po, pq = 1 / o, 1 / q; mo, mq = po.sum(1), pq.sum(1); po, pq = po / mo[:, None], pq / mq[:, None]; a, b = ~np.isnan(mo), ~np.isnan(mq) & ~X["bos"]; a &= ~X["bos"]; satir = [f"{'=' * 20} {si} {'=' * 20}", f"maç {int(b.sum())} · açılışı olan {int(a.sum())} · bahisçi payı: açılış %{100 * (np.nanmean(mo) - 1):.1f}, son %{100 * (np.nanmean(mq) - 1):.1f}" if a.any() else f"maç {int(b.sum())} · sadece son oran var · bahisçi payı %{100 * (np.nanmean(mq) - 1):.1f}"]
        f = np.where(q[:, 0] <= q[:, 2], 0, 2); fav = 100 * (f[b] == r[b]).mean(); k = {"site": si, "n": int(b.sum()), "pay": 100 * (np.nanmean(mq) - 1), "fav": fav, "son": 1000 * (lg(pq[b], r[b]) - lg(P[1][b], r[b])).mean(), "ac": 1000 * (lg(po[a], r[a]) - lg(P[0][a], r[a])).mean() if a.any() else float("nan"), "yak": 100 * np.abs(po[a] - P[1][a]).mean() if a.any() else float("nan"), "ac_yak": 100 * np.abs(P[0][a] - P[1][a]).mean() if a.any() else float("nan")}
        roi = lambda T_, m, y_: 100 * np.where(r[m] == y_, T_[m, y_], 0).mean() - 100
        k["roi"] = [roi(q, b, y_) for y_ in range(3)]; k["froi"] = 100 * np.where(f[b] == r[b], q[b][np.arange(int(b.sum())), f[b]], 0).mean() - 100; KS.append(k)
        satir.append(f"favori tuttu %{fav:.1f} · son oranla hep favori oynasan %{k['froi']:+.1f} · hep 1: %{k['roi'][0]:+.1f}, hep X: %{k['roi'][1]:+.1f}, hep 2: %{k['roi'][2]:+.1f} (vergisiz)")
        if a.any():
            dg = (np.abs(q[a] / o[a] - 1) > .01).any(1); fo = np.where(o[a][:, 0] <= o[a][:, 2], 0, 2); fd = q[a][np.arange(len(fo)), fo] / o[a][np.arange(len(fo)), fo] - 1; rr = r[a]
            satir.append(f"oranı değişen maç %{100 * dg.mean():.0f} · favorisi düşen {int((fd < -.01).sum())} maç (tuttu %{100 * (rr[fd < -.01] == fo[fd < -.01]).mean():.0f}) · çıkan {int((fd > .01).sum())} maç (tuttu %{100 * (rr[fd > .01] == fo[fd > .01]).mean():.0f}) · aynı {int((np.abs(fd) <= .01).sum())} maç (tuttu %{100 * (rr[np.abs(fd) <= .01] == fo[np.abs(fd) <= .01]).mean():.0f})")
        satir += ["", "Parantez içi: o maçların oranlarının söylediği normal yüzde.", "", "### EN DİKKAT ÇEKENLER (eski ve yeni dönemin ikisinde de normalden çok gelen)"]; I = [i for ai, of, ad in BL[si] for i in range(of, of + len(ad))]; L, c = sapma(I, 40); satir += L + [f"  toplam {c}. Bunların çoğu şansla da çıkar, OZET.txt'deki şans payına bak."]
        for ai, of, ad in BL[si]:
            I = list(range(of, of + len(ad)))
            if ai.startswith("birebir"): I = sorted(I, key=lambda i: -T[i, 0])[:60]
            satir += ["", f"### {ai[0].upper() + ai[1:]} · {len(ad)} grup" + (" (en kalabalık 60)" if len(ad) > 60 and ai.startswith("birebir") else ""), bas] + [sat(i, grup[i][2]) for i in I]
        open(f"{C}/siteler/{re.sub('[^A-Za-z0-9]+', '_', si)}.txt", "w", encoding="utf-8").write("\n".join(satir) + "\n")
    # karşılaştırma
    L = ["SİTELERİN KARŞILAŞTIRMASI", "", "1) KİM DAHA DOĞRU? Puan, aynı maçlarda bütün sitelerin ortancasına göre hata farkıdır: eksi daha iyi, artı daha kötü.", f"{'site':18}{'maç':>7}{'payı':>7}{'favori':>8}{'son oran':>10}{'açılış':>9}{'açılışı sona uzak':>19}"]
    for k in sorted(KS, key=lambda k: k["son"]): L.append(f"{k['site'][:18]:18}{k['n']:>7}{k['pay']:>6.1f}%{k['fav']:>7.1f}%{k['son']:>+10.1f}{k['ac']:>+9.1f}{k['yak']:>12.2f} (piyasa {k['ac_yak']:.2f})")
    L += ["", "'Açılışı sona uzak': sitenin açılışı, piyasanın son haline ortalama kaç puan uzak. Küçük olan site baştan doğru açıyor.", ""]
    for b, ai, ka in (("2) SİTE PİYASADAN AYRILINCA KİM HAKLI ÇIKTI", "piyasadan ayrılma", 60), ("3) TEK BAŞINA HAREKET EDEN SİTE", "tek başına hareket", 60), ("4) İKİ SİTE TERS YÖNDE GİDİNCE", "iki site ters yönde", 60), ("5) KAÇ SİTE FAVORİYİ DÜŞÜRMÜŞ", "kaç site düşürdü", 80)):
        I = [i for i, g_ in enumerate(grup) if g_[1] == ai]
        if ai == "kaç site düşürdü": L += ["", b, bas] + [sat(i, grup[i][2].replace("favori şansı ", "").replace("sitelerin ", "").replace("'u favoriyi düşürmüş", "'u düşürmüş")) for i in I]; continue
        S = sorted(((ZT[i, j], i, j) for i in I for j in range(3) if n[i, :, j].sum() >= 40), reverse=True); L += ["", b + f" · {len(I)} durum, maç sonucunda en çok sapan {ka}"] + [f"  {grup[i][0][:26]:26} {grup[i][2]:62} {AD[j]} {int(YT[i, j])}/{int(T[i, j])} %{100 * YT[i, j] / T[i, j]:.0f} (normali %{100 * ET[i, j] / T[i, j]:.0f}) · eski/yeni güç {Z[i, 0, j]:+.1f}/{Z[i, 1, j]:+.1f}" for z, i, j in S[:ka]]
    open(C + "/KARSILASTIRMA.txt", "w", encoding="utf-8").write("\n".join(L) + "\n")
    with gzip.open(C + "/gruplar.csv.gz", "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["site", "aile", "grup", "mac"] + [f"{a} {t}" for a in AD for t in ("%", "normal%", "guc_eski", "guc_yeni", "volkano_n", "volkano_vergili_roi")])
        for i, g_ in enumerate(grup):
            s = []
            for j in range(len(AD)): t = T[i, j]; q = vn[i, :, j].sum(); s += [round(100 * YT[i, j] / t, 1), round(100 * ET[i, j] / t, 1), round(Z[i, 0, j], 2), round(Z[i, 1, j], 2)] if t else ["", "", "", ""]; s += [int(q), round(100 * vk[i, :, j].sum() / q, 1) if q else ""]
            w.writerow([*g_, int(T[i, 0])] + s)
    X["KS"] = KS; paketle()


def ozet(X, s, gmax, pmax, ga, pa, son):
    import numpy as np
    AD, grup, n, y, e, Z, ZT, vn, vk, Zp = (s[k] for k in ("AD", "grup", "n", "y", "e", "Z", "ZT", "vn", "vk", "Zp")); T, YT, ET = n.sum(1), y.sum(1), e.sum(1); i = len(gmax); KS = sorted(X["KS"], key=lambda k: k["son"])
    es = float(np.quantile(gmax, .95)) if i >= 3 else None; ep = float(np.quantile(pmax, .95)) if i >= 3 else None; gun = lambda t: time.strftime("%d.%m.%Y", time.localtime(t))
    L = [f"TAM TARAMA ÖZETİ · {sa()} · {'BİTTİ' if son else 'SÜRÜYOR'}", f"{X['N']} maç ({gun(X['t'][0])} - {gun(X['t'][-1])}) · {len(X['site'])} site · {len(grup)} grup × {len(AD)} sonuç = {len(grup) * len(AD)} deneme", f"ilk yarısı bilinen {int((~np.isnan(X['iy'][:, 0])).sum())} maç · karıştırma sayısı {i}", "",
         "NASIL OKUNUR: Her grupta sonuç, o maçların oranlarının söylediği normal yüzdeyle karşılaştırılır. Maçlar eski (%60) ve yeni (%40) diye ikiye bölünür, ikisinde de çıkmayan sayılmaz. Bu kadar deneme yapınca bazıları şansla da çıkar; kaç tanesinin şansla çıkacağı, sonuçlar karıştırılarak ölçülür.", "", "1) GERÇEK Mİ, ŞANS MI?"]
    if i >= 3:
        a, b = int(s["g1"].sum()), np.array([sum(q) for q in ga]); c, d = int(s["p1"].sum()), np.array([sum(q) for q in pa])
        L += [f"  Normalden çok gelen (iki dönemde de): GERÇEK {a} · şansla ortalama {b.mean():.0f} (en çok {b.max()}) · karıştırmaların %{100 * (b >= a).mean():.0f}'i gerçeği geçti", f"  Volkano'da vergiden sonra kârlı (iki dönemde de): GERÇEK {c} · şansla ortalama {d.mean():.0f} (en çok {d.max()}) · karıştırmaların %{100 * (d >= c).mean():.0f}'i gerçeği geçti",
              f"  Tek başına güvenilir sayılması için gereken güç: {es:.1f} (sonuç), {ep:.1f} (para)", "", f"  {'başlık':28}{'gerçek':>8}{'şans ort.':>11}{'para':>7}{'şans ort.':>11}"]
        for j, q in enumerate(s["ail"]): m = s["aile"] == q; L.append(f"  {q:28}{int(s['g1'][m].sum()):>8}{np.mean([z[j] for z in ga]):>11.1f}{int(s['p1'][m].sum()):>7}{np.mean([z[j] for z in pa]):>11.1f}")
    else: L.append("  Henüz ölçülüyor.")
    def liste(U, M, esik, ka, para):
        ix = np.argwhere(M); ix = sorted(ix.tolist(), key=lambda q: -U[q[0], q[1]]); R, gor = [], set()
        for g_, j in ix:
            k = (AD[j], round(float(YT[g_, j])), round(float(T[g_, j])))
            if k in gor: continue
            gor.add(k); q = vn[g_, :, j].sum(); v = f" · Volkano {int(q)} maç vergili %{100 * vk[g_, :, j].sum() / q:+.0f} (eski %{100 * vk[g_, 0, j] / max(vn[g_, 0, j], 1):+.0f}, yeni %{100 * vk[g_, 1, j] / max(vn[g_, 1, j], 1):+.0f})" if q >= 20 else ""
            R.append(f"  {'★' if esik and U[g_, j] >= esik else ' '} {grup[g_][0]} | {grup[g_][2]} | {AD[j]}: {int(YT[g_, j])}/{int(T[g_, j])} %{100 * YT[g_, j] / T[g_, j]:.0f} (normali %{100 * ET[g_, j] / T[g_, j]:.0f}){v} · güç {U[g_, j]:.1f}")
            if len(R) >= ka: break
        return R or ["  yok"]
    L += ["", "★ = şansla açıklanamayacak kadar güçlü. Yıldızsızlar sadece aday, güvenilmez.", "", "2) NORMALDEN EN ÇOK SAPANLAR (iki dönemde de)"] + liste(s["uy"], s["g1"], es, 40, False) + ["", "3) VOLKANO ORANIYLA VERGİDEN SONRA KÂRLI ÇIKANLAR (iki dönemde de, en az 60 bahis)"] + liste(s["up"], s["p1"], ep, 40, True)
    bb = np.array([g_[1].startswith("birebir") for g_ in grup]); yok = []
    for g_, j in np.argwhere(bb[:, None] & (YT[:, :3] == 0) & (T[:, :3] >= 20) & (ET[:, :3] >= .03 * T[:, :3])): yok.append((float(np.log(1 - ET[g_, j] / T[g_, j]) * T[g_, j]), f"    {grup[g_][0]} | {grup[g_][2]} | {AD[j][3:]} hiç gelmemiş: 0/{int(T[g_, j])} (normalde {ET[g_, j]:.1f} gelirdi)"))
    yok.sort(); L += ["", f"4) BİREBİR AYNI ORANDA HİÇ GELMEYEN SONUÇLAR (en az 20 maç): {s['hg']} tane" + (f" · şansla ortalama {np.mean(s['ha']):.0f}" if s["ha"] else "")]
    q = bb[:, None] & (y[:, 0, :3] == 0) & (n[:, 0, :3] >= 12) & (e[:, 0, :3] >= .08 * n[:, 0, :3]) & (n[:, 1, :3] >= 3); a, b, c = y[:, 1, :3][q].sum(), n[:, 1, :3][q].sum(), e[:, 1, :3][q].sum()
    if b: L.append(f"  SINAV: eski dönemde hiç gelmemiş {int(q.sum())} durum yeni dönemde denendi: {int(b)} kez çıktı, %{100 * a / b:.1f}'inde GELDİ (oranların dediği %{100 * c / b:.1f}). Yakınsa 'hiç gelmemiş' demenin değeri yok, belirgin düşükse var.")
    for alt, ust, ad in ((2, 99, "eski dönemde normalden ÇOK gelen"), (-99, -2, "eski dönemde normalden AZ gelen")):
        q = bb[:, None] & (Z[:, 0, :3] >= alt) & (Z[:, 0, :3] <= ust) & (n[:, 1, :3] >= 5); a, b, c = y[:, 1, :3][q].sum(), n[:, 1, :3][q].sum(), e[:, 1, :3][q].sum(); a0, b0, c0 = y[:, 0, :3][q].sum(), n[:, 0, :3][q].sum(), e[:, 0, :3][q].sum()
        if b: L.append(f"  SINAV: {ad} {int(q.sum())} durum: eskide %{100 * a0 / b0:.1f} (normali %{100 * c0 / b0:.1f}) → yenide %{100 * a / b:.1f} (normali %{100 * c / b:.1f})")
    L += ["  Normale en aykırı 25'i:"] + ([q for _, q in yok[:25]] or ["  yok"])
    L += ["", "5) SİTELERİN DOĞRULUK SIRASI (son oran; eksi = piyasa ortancasından iyi)"] + [f"  {j + 1:2}. {k['site']:18} {k['son']:+.1f}   favori %{k['fav']:.1f}   {k['n']} maç   pay %{k['pay']:.1f}" for j, k in enumerate(KS)]
    L += ["", "Ayrıntı: KARSILASTIRMA.txt ve siteler klasörü."]; open(C + "/OZET.txt", "w", encoding="utf-8").write("\n".join(L) + "\n"); paketle()


def paketle():
    try:
        h = KOK + "/static/tam_tarama.zip"; os.makedirs(KOK + "/static", exist_ok=True)
        with zipfile.ZipFile(h + ".yeni", "w", zipfile.ZIP_DEFLATED) as z:
            for p in [C + "/OZET.txt", C + "/KARSILASTIRMA.txt", C + "/gruplar.csv.gz", *sorted(glob.glob(C + "/siteler/*.txt"))]:
                if os.path.exists(p): z.write(p, os.path.relpath(p, C))
        os.replace(h + ".yeni", h)
    except Exception as ex: yaz(f"zip hazırlanamadı: {str(ex)[:80]}")


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "durum"
    if k == "calis":
        try: calis()
        except Exception as ex: yaz("HATA: " + repr(ex)[:300] + " | " + traceback.format_exc()[-500:].replace("\n", " / ")); raise
    elif k == "dur": subprocess.run(["systemctl", "stop", "tam-tarama"]); print("durduruldu")
    else: {"baslat": baslat, "durum": durum}[k]()
