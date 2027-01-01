"""AÇILIŞ / KELLY / ŞÜPHELİ HAREKET / SBOBET + BET-AT-HOME TARAMASI (01.01 kullanıcı isteği). SADECE OKUR, bahis yok. tam_tarama.py'nin veri okuyucusunu kullanır (yanında durmalı).
1) Açılış oranıyla sonucu en iyi bilen site  2) Açılışta en düşük Kelly verdiği sonuç en çok kazanan site  3) Beklenmedik biten (sürpriz, dönüş) maçlarda oran değişimiyle bunu en belirgin gösteren site  4) Sbobet ve Bet-at-home: ne yapıyor, istikrarlı mı, anormalliği var mı
Kelly = sitenin oranı × piyasanın (diğer sitelerin ortancası) ihtimali. Düşük Kelly = site o sonuca piyasadan az ödüyor. Payı farklı siteler karışmasın diye 'göreli Kelly' = o sonucun Kelly'si / sitenin üç sonuç ortalaması.
  python3 acilis_tarama.py baslat [08:00] · durum · dur        Sonuç: /root/acilis_tarama/OZET.txt, SBOBET.txt, BETATHOME.txt"""
import json, math, os, pickle, re, sqlite3, subprocess, sys, time, traceback, warnings
C = os.environ.setdefault("CIKTI", "/root/acilis_tarama"); sys.path[:0] = [p for p in ("/root/tam_tarama/lib", "/root/wingo_tarama/lib") if os.path.isdir(p)]
ESKI, IKI = .6, ("Sbobet", "Bet-at-home"); warnings.simplefilter("ignore"); sa = lambda: time.strftime("%d.%m %H:%M", time.gmtime(time.time() + 10800))


def yaz(s):
    print(sa(), s, flush=True); open(C + "/ilerleme.txt", "a").write(f"{sa()} {s}\n")


def baslat():
    bit = sys.argv[2] if len(sys.argv) > 2 else "08:00"; os.makedirs(C, exist_ok=True); open(C + "/ilerleme.txt", "w").close(); [os.remove(f"{C}/{f}") for f in ("kayit.pkl", "OZET.txt", "SBOBET.txt", "BETATHOME.txt", "GRUPLAR.csv") if os.path.exists(f"{C}/{f}")]
    try: import numpy
    except ImportError: sys.exit("numpy bulunamadı, hiçbir şey başlamadı. Bu satırı Claude'a at.")
    if not os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tam_tarama.py")): sys.exit("tam_tarama.py yanında yok, hiçbir şey başlamadı.")
    for u in ("tam-tarama", "wingo-tarama"):
        if subprocess.run(["systemctl", "is-active", "-q", u]).returncode == 0: sys.exit(f"{u} hâlâ çalışıyor, bitmeden başlatmadım.")
    bos = int(re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())[1]) // 1024; print(f"boş bellek {bos} MB")
    if bos < 750: sys.exit("DUR: boş bellek az, botları riske atmamak için başlatmadım. Bu satırı Claude'a at.")
    subprocess.run(["systemctl", "stop", "acilis-tarama"], capture_output=True); subprocess.run(["systemctl", "reset-failed", "acilis-tarama"], capture_output=True)
    hh, mm = map(int, bit.split(":")); t = time.time(); son = (t + 10800) // 86400 * 86400 - 10800 + hh * 3600 + mm * 60; son += 86400 * (son < t + 300)
    r = subprocess.run(["systemd-run", "--unit=acilis-tarama", "-p", "Restart=on-failure", "-p", "RestartSec=120", "-p", "StartLimitIntervalSec=0", "-E", f"BITTS={son:.0f}", "-p", "Nice=19", "-p", "CPUWeight=10", "-p", "IOSchedulingClass=idle", "-p", "MemoryMax=700M", "-p", "MemorySwapMax=0", "-p", "OOMScoreAdjust=1000", "-E", "CIKTI=" + C, "-E", "MALLOC_MMAP_THRESHOLD_=1000000", "-E", "OMP_NUM_THREADS=1", "-E", "OPENBLAS_NUM_THREADS=1", sys.executable, "-u", os.path.abspath(__file__), "calis", bit], capture_output=True, text=True)
    if r.returncode: sys.exit("başlatılamadı: " + r.stderr[-300:])
    print(f"BAŞLADI, geri planda {bit}'a kadar çalışacak. Termux'u kapatabilirsin. İlk 90 saniye:", flush=True); time.sleep(90); durum()


def durum():
    a = subprocess.run(["systemctl", "is-active", "acilis-tarama"], capture_output=True, text=True).stdout.strip(); print("çalışıyor" if a == "active" else "çalışmıyor (bitti ya da durdu)"); print("".join(open(C + "/ilerleme.txt").readlines()[-8:]))
    if a != "active": print(subprocess.run(["journalctl", "-u", "acilis-tarama", "-n", "6", "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout[-900:])


def ayar(P, y):
    """piyasa ihtimalini gerçek sıklığa göre düzeltir (favori/sürpriz sapması kalmasın)"""
    import numpy as np
    L = np.log(np.clip(P, .004, .99)); b = np.array([1., 0, 0])
    for _ in range(25):
        q = np.exp(L * b[0] + np.array([0, b[1], b[2]])); q /= q.sum(1, keepdims=True); O = np.eye(3)[y]; F = np.stack([L, np.tile([0, 1., 0], (len(L), 1)), np.tile([0, 0, 1.], (len(L), 1))], 2); m = (q[:, :, None] * F).sum(1); g = ((O - q)[:, :, None] * F).sum((0, 1)); H = np.einsum("ij,ijk,ijl->kl", q, F, F) - m.T @ m; s = np.linalg.solve(H, g); b += s
        if abs(s).max() < 1e-7: break
    q = np.exp(L * b[0] + np.array([0, b[1], b[2]])); return q / q.sum(1, keepdims=True)


def etki(LL, w, tur=12):
    """maçın zorluğunu çıkarıp site farkı (her site farklı maçlara baktığı için)"""
    import numpy as np
    V = ~np.isnan(LL); A = np.where(V, LL, 0); s = np.zeros(LL.shape[1]); n = V.sum(1); W = V * w[:, None]; top = np.maximum(W.sum(0), 1e-9)
    for _ in range(tur): m = ((A - V * s).sum(1)) / np.maximum(n, 1); s = (w[:, None] * (A - V * m[:, None])).sum(0) / top; s -= np.median(s)
    return s


def calis():
    import numpy as np, tam_tarama as T
    t0 = time.time(); hh, mm = map(int, (sys.argv[2] if len(sys.argv) > 2 else "08:00").split(":")); g = (t0 + 10800) // 86400 * 86400 - 10800; BIT = g + hh * 3600 + mm * 60; BIT += 86400 * (BIT < t0 + 300); BIT = float(os.environ.get("BITTS", BIT)); BIT = min(BIT, t0 + float(os.environ.get("SURE", 1e9)))
    X = T.yukle(); AD, Y, VO = T.sonuclar(X); N = X["N"]; es = np.arange(N) < int(N * ESKI); y3 = Y[:, :3].argmax(1); i = np.arange(N); SY = [s for s in X["site"] if s != "Volkano" and (~np.isnan(X["O"][s][0][:, 0])).sum() >= 300]
    if os.environ.get("HILE"):                                                        # sınama: Sbobet açılışta 1'i piyasadan çok görünce ev sahibi daha çok kazansın
        o = X["O"]["Sbobet"][0]; p = (1 / o) / (1 / o).sum(1, keepdims=True); P_ = T.ortak(X)[0]; k = (p[:, 0] - P_[:, 0] > .02) & (np.random.default_rng(1).random(N) < .5); X["ms"][k] = [2, 0]; AD, Y, VO = T.sonuclar(X); y3 = Y[:, :3].argmax(1)
    P = T.ortak(X); bos = X["bos"]; E = T.beklenen(X, Y, P[1], VO[:, AD.index("Üst 2.5")]); mj = lambda O: (1 / O) / (1 / O).sum(1, keepdims=True)
    A = np.stack([mj(X["O"][s][0]) for s in SY], 1).astype(np.float32); B = np.stack([mj(X["O"][s][1]) for s in SY], 1).astype(np.float32); pay = {s: 100 * np.nanmean((1 / X["O"][s][0]).sum(1) - 1) for s in SY}; P0 = np.nanmedian(A, 1); P0 /= P0.sum(1, keepdims=True); P1 = np.nanmedian(B, 1); P1 /= P1.sum(1, keepdims=True); ns = (~np.isnan(A[:, :, 0])).sum(1)
    sap = np.abs(B - P1[:, None]).max(2) > .20; bozuk = {s: int(np.nansum(sap[:, j])) for j, s in enumerate(SY)}; B[sap] = np.nan                                                        # maç başladıktan sonra alınmış / hatalı görünen son oran
    ok = (ns >= 5) & ~np.isnan(P0[:, 0]) & ~bos; A[~ok] = np.nan; B[~ok] = np.nan; C0, C1 = np.full((N, 3), 1 / 3), np.full((N, 3), 1 / 3); C0[ok], C1[ok] = ayar(P0[ok], y3[ok]), ayar(P1[ok], y3[ok])
    try:
        c = sqlite3.connect(f"file:{T.D}nowgoal.db?mode=ro", uri=True, timeout=60); k = {r[1] for r in c.execute("PRAGMA table_info(ng_match)")}; LG = dict(c.execute("SELECT mid, COALESCE(league_ng, league_vk) FROM ng_match WHERE ft_h IS NOT NULL").fetchall()) if "league_ng" in k and "league_vk" in k else {}; c.close()
    except Exception as ex: LG = {}; yaz("lig adı okunamadı " + str(ex)[:60])
    lig = np.array([str(LG.get(m) or "?") for m in X["mid"]]); lig = np.array([f"deneme {z % 9}" for z in range(N)]) if os.environ.get("LIG_TEST") else lig; yaz(f"maç {N}, en az 5 sitede açılışı olan {int(ok.sum())}, site {len(SY)}, lig {len(set(lig)) - 1}"); hv = ~np.isnan(X["iy"][:, 0])
    # ---------- 1) açılış isabeti
    LL = -np.log(np.clip(A[i, :, y3], .002, 1)).astype(float); LC = -np.log(np.clip(B[i, :, y3], .002, 1)).astype(float); one = ok.astype(float); S1 = dict(hep=etki(LL, one), eski=etki(LL, one * es), yeni=etki(LL, one * ~es), son=etki(LC, one), boot=[]); fv = P0.max(1); BN = [(0, .40, "denk maçlar (favori %40 altı)"), (.40, .5, "hafif favori (%40-50)"), (.5, .62, "favori (%50-62)"), (.62, 1.1, "ezici favori (%62+)")]; S1["bant"] = [(ad, etki(LL, one * (fv >= a) * (fv < b)), ((fv >= a) & (fv < b) & ok).sum()) for a, b, ad in BN]; nA = (~np.isnan(LL)).sum(0); u_, c_ = np.unique(lig[ok], return_counts=True); LS = []
    for l in u_[np.argsort(-c_)]:
        k = ok & (lig == l)
        if l == '?' or k.sum() < 120 or len(LS) >= 25: continue
        z = (~np.isnan(LL[k])).sum(0); e_ = np.where(z >= .6 * k.sum(), etki(LL, one * k), 9); LS.append((l, int(k.sum()), np.argsort(e_)[:3], e_))
    fh = np.array([np.nanmean(np.where(np.isnan(A[:, j, 0]), np.nan, np.nan_to_num(A[:, j]).argmax(1) == y3)) for j in range(len(SY))]); ort = np.array([np.nanmean(np.where(np.isnan(A[:, j, 0]), np.nan, P0.argmax(1) == y3)) for j in range(len(SY))]); yak = np.array([100 * np.nanmean(np.abs(A[:, j] - P1)) for j in range(len(SY))])
    # ---------- 2 ve 3) maç × sonuç satırları
    G = []; pd_ = np.repeat(es, 3); W = (np.eye(3)[y3]).ravel(); e0, e1 = C0.ravel(), C1.ravel(); tip = np.where(P0 == P0.max(1, keepdims=True), 0, np.where(np.arange(3) == 1, 1, 2)).ravel(); TA = ["favori", "beraberlik", "sürpriz taraf"]
    def ek(bas, site, aile, kod, ad): kod = kod.ravel().astype(np.int32); kod[~np.repeat(ok, 3)] = -1; G.append((bas, site, aile, kod, ad))
    dil = lambda v, L: np.where(np.isnan(v), -1, np.digitize(np.nan_to_num(v), L)); KR = [.94, .97, .99, 1.01, 1.03, 1.06]; KM = [.82, .86, .9, .94, .98, 1.02]; DG = [-.25, -.15, -.10, -.05, -.02, .02, .05, .10, .15, .25]; bn = lambda L, f: [f(None, L[0])] + [f(a, b) for a, b in zip(L, L[1:])] + [f(L[-1], None)]
    KRa = bn(KR, lambda a, b: f"göreli Kelly {b:.2f} altı" if a is None else f"göreli Kelly {a:.2f} üstü" if b is None else f"göreli Kelly {a:.2f}-{b:.2f}"); KMa = bn(KM, lambda a, b: f"Kelly {b:.2f} altı" if a is None else f"Kelly {a:.2f} üstü" if b is None else f"Kelly {a:.2f}-{b:.2f}"); yd = lambda x: f"%{abs(100 * x):.0f}"; DGa = bn(DG, lambda a, b: f"{yd(b)}+ düştü" if a is None else f"{yd(a)}+ çıktı" if b is None else "sabit" if a < 0 < b else f"{yd(b)}-{abs(100 * a):.0f} düştü" if b <= 0 else f"{yd(a)}-{100 * b:.0f} çıktı")
    hr = np.stack([X["O"][s][1] / X["O"][s][0] - 1 for s in SY], 1); hr[np.isnan(B)] = np.nan; pm = np.nanmedian(hr, 1); KG = np.full(A.shape, np.nan, np.float32)
    for j, s in enumerate(SY):
        d = np.delete(A, j, 1); m = np.nanmedian(d, 1); m /= m.sum(1, keepdims=True); kel = X["O"][s][0] * m; kel[np.isnan(A[:, j])] = np.nan; gk = kel / kel.mean(1, keepdims=True); KG[:, j] = gk; en = gk == gk.min(1, keepdims=True); tp = tip.reshape(N, 3)
        ek(2, s, "en düşük Kelly", np.where(en, 0, -1), ["açılışta en düşük Kelly verdiği sonuç"]); ek(2, s, "en düşük Kelly, tür", np.where(en, tp, -1), [f"en düşük Kelly {x}de" if x != "beraberlik" else "en düşük Kelly beraberlikte" for x in ("favori", "beraberlik", "sürpriz taraf")]); ek(2, s, "göreli Kelly", dil(gk, KR), KRa); ek(2, s, "Kelly", dil(kel, KM), KMa)
        h = hr[:, j]; ek(3, s, "değişim", np.where(np.isnan(h), -1, tp * 20 + dil(h, DG)), {a * 20 + b: f"{TA[a]} {DGa[b]}" for a in range(3) for b in range(len(DGa))}); ek(3, s, "piyasadan fazla hareket", np.where(np.isnan(h), -1, tp * 20 + dil(h - pm, DG)), {a * 20 + b: f"{TA[a]}, piyasadan {DGa[b]}" for a in range(3) for b in range(len(DGa))}); ek(3, s, "tek başına düşürdü", np.where((h <= -.08) & (pm > -.02), tp, -1), [f"{x}: piyasa dururken tek başına %8+ düşürdü" for x in TA])
    rk = np.nansum(KG == np.nanmin(KG, 2, keepdims=True), 1) / np.maximum(ns, 1)[:, None]; ek(2, "BÜTÜN SİTELER", "ortak en düşük Kelly", np.digitize(rk, [.2, .4, .6, .8]), ["sitelerin %20'den azı", "%20-40'ı", "%40-60'ı", "%60-80'i", "sitelerin %80'inden çoğu en düşük Kelly'yi buna vermiş"])
    AdG, kd, bas_ = [], [], 0
    for (b, s, al, k, ad) in G:
        m = int(k.max()) + 1 if (k >= 0).any() else 0; kd.append(np.where(k >= 0, (k + bas_) * 2 + pd_, -1)); AdG += [(b, s, al, (ad.get(z, "") if isinstance(ad, dict) else ad[z])) for z in range(m)]; bas_ += m
    Kx = [(k >= 0).nonzero()[0].astype(np.int32) for k in kd]; Kd = [k[q].astype(np.int32) for k, q in zip(kd, Kx)]; del kd; G.clear(); M = bas_
    def topla(v): r = np.zeros(2 * M); [np.add(r, np.bincount(a, weights=v[q], minlength=2 * M), out=r) for a, q in zip(Kd, Kx)]; return r.reshape(M, 2)[:, ::-1]                       # [:,0]=eski
    n = topla(np.ones(3 * N)); w = topla(W); x0, x1 = topla(e0), topla(e1); v0, v1 = topla(e0 * (1 - e0)), topla(e1 * (1 - e1)); zz = lambda w_, x, v: ((w_ - x) / np.sqrt(np.maximum(v, .5)), (w_ - x).sum(1) / np.sqrt(np.maximum(v.sum(1), .5))); yet = (n.sum(1) >= 60) & (n.min(1) >= 15) & (x1.sum(1) >= 5); B_ = np.array([a[0] for a in AdG])
    Z0, T0 = zz(w, x0, v0); Z1, T1 = zz(w, x1, v1); ge = lambda Z: yet & (Z[:, 0] >= 1.5) & (Z[:, 1] >= 1.5); olc = lambda Z, t_, b: (int((ge(Z) & (B_ == b)).sum()), float(np.where(yet & (B_ == b), t_, -9).max()))
    # sürpriz / dönüş maçlarında ayırt etme gücü (AUC): kazanan sürpriz taraf ile kazanamayanlar arasında oran hareketi ne kadar ayrışıyor
    sup = (P0 <= .27) & ok[:, None]; ih, ia = X["iy"].T; ger = np.stack([(ih < ia), np.zeros(N, bool), (ih > ia)], 1) & hv[:, None] & ok[:, None]; HA = [("sürpriz galibiyet (açılışta %27 altı)", sup, 0), ("ilk yarıyı geride kapatıp kazanan (1/2, 2/1)", ger, 1)]; AU = []
    for had, m, _ in HA:
        for j, s in enumerate(SY + ["PİYASA ORTASI"]):
            h = (hr[:, j] if j < len(SY) else pm).copy(); u = np.nonzero((m & ~np.isnan(h)).ravel())[0]
            if len(u) < 200: continue
            f = -h.ravel()[u]; _, inv, cn = np.unique(f, return_inverse=True, return_counts=True); r = (np.cumsum(cn) - (cn - 1) / 2)[inv]; r2 = None
            if j < len(SY): f2 = -pm.ravel()[u]; _, inv, cn = np.unique(f2, return_inverse=True, return_counts=True); r2 = (np.cumsum(cn) - (cn - 1) / 2)[inv]
            AU.append((had, s, u.astype(np.int32), r.astype(np.float32), None if r2 is None else r2.astype(np.float32)))
    def auc(W_): 
        R = []
        for _, _, u, r, r2 in AU: q = W_[u] > .5; k = q.sum(); t_ = k * (len(u) - k); f = lambda z: (z[q].sum() - k * (k + 1) / 2) / t_ if t_ else .5; R.append((f(r), f(r2) if r2 is not None else np.nan, k))
        return np.array(R, float)
    AG = auc(W); yaz(f"Kelly/hareket grubu {M} · iki dönemde de beklenenden çok kazanan {int(ge(Z1).sum())}")
    # ligler: sürpriz tarafın oranı sert düşüp (piyasa ortası %12+) kazanmış mı
    du = (pm <= -.12) & (P0 <= .45) & ok[:, None]; LT = []
    for l in sorted(set(lig) - {"?"}):
        k = (du & (lig == l)[:, None]).ravel(); 
        if k.sum() >= 15: LT.append((l, np.nonzero(k)[0]))
    lz = lambda W_: np.array([(W_[k].sum() - e1[k].sum()) / math.sqrt((e1[k] * (1 - e1[k])).sum()) for _, k in LT]) if LT else np.array([0.])
    LZ = lz(W)
    # ---------- 4) Sbobet ve Bet-at-home davranış kalıpları × 43 sonuç
    GR = T.Gruplar(X, es); tp0 = P0.argmax(1); ek4 = lambda s, aile, kod, ad, az=40: GR.ekle(s, aile, np.where(ok, kod, -1), ad, az); FX = {}; SP = [-.04, -.02, -.01, .01, .02, .04]; SPa = bn(SP, lambda a, b: f"{abs(100 * b):.0f}+ puan az" if a is None else f"{100 * a:.0f}+ puan çok" if b is None else "aynı (±1)" if a < 0 < b else f"{abs(100 * b):.0f}-{abs(100 * a):.0f} puan az" if b <= 0 else f"{100 * a:.0f}-{100 * b:.0f} puan çok")
    for s in IKI:
        if s not in SY: continue
        j = SY.index(s); o, q = X["O"][s]; h = hr[:, j]; va = ~np.isnan(A[:, j, 0]); vb = va & ~np.isnan(B[:, j, 0]); mo = (1 / o).sum(1) - 1; mc = (1 / q).sum(1) - 1; nt = lambda k, v: np.where(v, k, -1)
        for a in range(3):
            ek4(s, "açılışta piyasadan farkı", dil(A[:, j, a] - P0[:, a], SP), lambda k, a=a: f"açılışta {'1X2'[a]} ihtimalini piyasadan {SPa[k]} görmüş"); ek4(s, "son oranda piyasadan farkı", dil(B[:, j, a] - P1[:, a], SP), lambda k, a=a: f"son oranda {'1X2'[a]} ihtimalini piyasadan {SPa[k]} görmüş")
            ek4(s, "oran değişimi", dil(h[:, a], DG), lambda k, a=a: f"{'1X2'[a]} oranı {DGa[k]}"); ek4(s, "piyasadan ayrı hareket", dil(h[:, a] - pm[:, a], DG), lambda k, a=a: f"{'1X2'[a]} oranı piyasaya göre {DGa[k]}")
            ek4(s, "piyasaya ters hareket", nt(np.where((h[:, a] <= -.03) & (pm[:, a] >= .03), 0, np.where((h[:, a] >= .03) & (pm[:, a] <= -.03), 1, -1)), vb), lambda k, a=a: f"{'1X2'[a]}: piyasa {'çıkarırken bu düşürdü' if k == 0 else 'düşürürken bu çıkardı'}", 25); ek4(s, "piyasa oynarken sabit", nt(np.where((np.abs(h[:, a]) < .01) & (np.abs(pm[:, a]) >= .05), (pm[:, a] > 0).astype(int), -1), vb), lambda k, a=a: f"{'1X2'[a]}: piyasa %5+ {'çıktı' if k else 'düştü'}, bu hiç oynatmadı", 25)
            on = np.round(np.nan_to_num(o[:, a]) * 100).astype(int); ek4(s, "açılış oranının son hanesi", nt(on % 10, va), lambda k, a=a: f"açılış {'1X2'[a]} oranı ..{k} ile bitiyor"); ek4(s, "birebir açılış", nt(on, va), lambda k, a=a: f"açılış {'1X2'[a]}={k / 100:.2f}"); ek4(s, "birebir son", nt(np.round(np.nan_to_num(q[:, a]) * 100).astype(int), vb), lambda k, a=a: f"son {'1X2'[a]}={k / 100:.2f}")
        sg = lambda v: np.where(v <= -.015, 0, np.where(v >= .015, 2, 1)); ek4(s, "üç oranın yönü", nt(sg(h[:, 0]) * 9 + sg(h[:, 1]) * 3 + sg(h[:, 2]), vb), lambda k: f"1{'↓=↑'[k // 9]} X{'↓=↑'[k // 3 % 3]} 2{'↓=↑'[k % 3]}"); MA = [.04, .05, .06, .07, .08, .1, .12]; mk = lambda ad: (lambda k: f"{ad} payı " + (f"%{100 * MA[0]:.0f} altı" if k == 0 else f"%{100 * MA[-1]:.0f} üstü" if k == len(MA) else f"%{100 * MA[k - 1]:.0f}-{100 * MA[k]:.0f}")); ek4(s, "pay", nt(np.digitize(np.nan_to_num(mo), MA), va), mk("açılış")); ek4(s, "pay", nt(np.digitize(np.nan_to_num(mc), MA), vb), mk("son")); DM = [-.02, -.01, -.003, .003, .01, .02]; ek4(s, "pay değişimi", nt(np.digitize(np.nan_to_num(mc - mo), DM), vb), lambda k: "payını " + ("2+ puan indirdi", "1-2 puan indirdi", "biraz indirdi", "değiştirmedi", "biraz artırdı", "1-2 puan artırdı", "2+ puan artırdı")[k])
        gk = KG[:, j]; ek4(s, "en düşük Kelly", nt(np.nan_to_num(gk, nan=9).argmin(1) * 3 + tp0, va), lambda k: f"açılışta en düşük Kelly {'1X2'[k // 3]}'de, piyasa favorisi {'1X2'[k % 3]}"); ek4(s, "hiç değişmedi", nt(np.where(np.abs(h).max(1) < .002, 0, -1), vb), lambda k: "açılıştan sona oran hiç değişmedi")
    if all(s in SY for s in IKI):
        a, b = (SY.index(s) for s in IKI); sg = lambda v: np.where(v <= -.03, 0, np.where(v >= .03, 2, 1))
        for z in range(3): v = ~np.isnan(hr[:, a, z]) & ~np.isnan(hr[:, b, z]); ek4("İKİSİ BİRLİKTE", "ikisinin yönü", np.where(v, sg(hr[:, a, z]) * 3 + sg(hr[:, b, z]), -1), lambda k, z=z: f"{'1X2'[z]}: Sbobet {('düşürdü', 'sabit', 'çıkardı')[k // 3]}, Bet-at-home {('düşürdü', 'sabit', 'çıkardı')[k % 3]}", 30); v = ~np.isnan(A[:, a, z]) & ~np.isnan(A[:, b, z]); fk = dil(A[:, a, z] - A[:, b, z], SP); ek4("İKİSİ BİRLİKTE", "açılış farkı", np.where(v, fk, -1), lambda k, z=z: f"açılışta {'1X2'[z]}: Sbobet, Bet-at-home'dan {SPa[k]} görmüş")
    var = ~np.isnan(Y); Yn, En = np.where(var, Y, 0), np.where(var, E, 0); K = Y.shape[1]; AB = T.topla(GR, np.c_[var, Yn, En, En * (1 - En)], es, 0); n4, y4, e4, v4 = (AB[:, :, a * K:(a + 1) * K] for a in range(4)); gr4 = [(s, al, ad) for s, al, k, L, _ in GR.K for ad in L]; g4s = np.array([g_[0] for g_ in gr4]); ys = lambda yy: ((yy - e4) / np.sqrt(np.maximum(v4, .4)), (yy - e4).sum(1) / np.sqrt(np.maximum(v4.sum(1), .4))); Q, QT = ys(y4); y4y = e4.sum(1) >= 4; g4 = lambda Q_: y4y & (Q_[:, 0] >= 1.5) & (Q_[:, 1] >= 1.5); yaz(f"Sbobet/Bet-at-home kalıbı {len(gr4)} × {K} sonuç · iki dönemde de tutan {int(g4(Q).sum())}")
    R = dict(locals()); SAN = dict(s2=[], s3=[], a2=[], au=[], lz=[], m4=[], c4=[]); R["SAN"] = SAN; R["gercek"] = dict(s2=olc(Z1, T1, 2), s3=olc(Z1, T1, 3), a2=(olc(Z0, T0, 2)), c4=[int(g4(Q)[g4s == s].sum()) for s in (*IKI, "İKİSİ BİRLİKTE")]); rapor(R, False); yaz(f"ilk rapor hazır ({time.time() - t0:.0f} sn), şimdi şans ölçümü: benzer maçların sonuçları karıştırılıyor"); rng = np.random.default_rng(1); gol = E[:, AD.index("Üst 2.5")]; it = 0; HS = f"{N}-{len(SY)}-{M}-{len(gr4)}-{int(ok.sum())}"
    if os.path.exists(C + "/kayit.pkl"):                                               # yarıda kesildiyse yapılan karıştırmalar kaybolmaz
        try:
            kz = pickle.load(open(C + "/kayit.pkl", "rb"))
            if kz["hs"] == HS: it = kz["it"]; [SAN[a].extend(b) for a, b in kz["san"].items()]; S1["boot"].extend(kz["boot"]); rng = np.random.default_rng(1000 + it); yaz(f"yarıda kesilmişti, {it}. karıştırmadan devam ediyor")
            else: yaz("yeni biten maçlar eklenmiş, karıştırma sayımı sıfırdan başladı")
        except Exception as ex: yaz("ara kayıt okunamadı: " + repr(ex)[:80])
    while True:
        t1 = time.time(); s = T.karistir(rng, P[1], hv, gol); W_ = np.eye(3)[y3[s]].ravel(); Z_, T_ = zz(topla(W_), x1, v1); SAN["s2"].append(olc(Z_, T_, 2)); SAN["s3"].append(olc(Z_, T_, 3)); SAN["au"].append(auc(W_)[:, 0]); SAN["lz"].append(float(lz(W_).max()))
        Q_, QT_ = ys(T.topla(GR, Yn[s], es, 0)); SAN["m4"].append([float(np.where(y4y & (g4s == z)[:, None], QT_, -9).max()) if (g4s == z).any() else 0 for z in (*IKI, "İKİSİ BİRLİKTE")]); SAN["c4"].append([int(g4(Q_)[g4s == z].sum()) for z in (*IKI, "İKİSİ BİRLİKTE")])
        s0 = T.karistir(rng, np.nan_to_num(P0, nan=1 / 3), hv, gol); Z_, T_ = zz(topla(np.eye(3)[y3[s0]].ravel()), x0, v0); SAN["a2"].append(olc(Z_, T_, 2)); S1["boot"].append(etki(LL, one * rng.poisson(1, N), 6)); it += 1; sure = time.time() - t1
        if it % 25 == 0 or it == 5: pickle.dump(dict(hs=HS, it=it, san=SAN, boot=S1["boot"]), open(C + "/kayit.tmp", "wb")); os.replace(C + "/kayit.tmp", C + "/kayit.pkl"); rapor(R, False); yaz(f"karıştırma {it} (tanesi {sure:.0f} sn)")
        if time.time() + sure > BIT or it >= 4000: break
    rapor(R, True); yaz(f"BİTTİ · {it} karıştırma · {(time.time() - t0) / 60:.0f} dk · dosya: python3 /root/acilis_tarama.py dosya")


def rapor(R, son):
    import numpy as np
    SY, S1, SAN, ok, A, B, P0, P1, N = (R[k] for k in ("SY", "S1", "SAN", "ok", "A", "B", "P0", "P1", "N")); it = len(SAN["s2"]); X = R["X"]; q95 = lambda L: float(np.quantile(L, .95)) if len(L) >= 5 else None; tr = lambda t: time.strftime("%d.%m.%Y", time.gmtime(t)); nA = R["nA"]; say = lambda *a: L.append("".join(a)); L = []
    say(f"AÇILIŞ / KELLY / ŞÜPHELİ HAREKET TARAMASI · {sa()} · {'BİTTİ' if son else 'SÜRÜYOR'}"); say(f"{int(ok.sum())} maç ({tr(X['t'][X['t'] > 0].min())} - {tr(X['t'].max())}), {len(SY)} site · karıştırma {it}"); say("★ = şansla açıklanamayacak kadar güçlü. Yıldızsız satır sadece aday.")
    say("", "\n1) AÇILIŞ ORANIYLA SONUCU EN İYİ BİLEN SİTE"); say("   puan: ortalama siteye göre isabet farkı, artı iyi (aynı maç zorluğuna göre düzeltilmiş). 'birinci' = maçlar yeniden çekildiğinde birinci gelme ihtimali"); bt = np.array(S1["boot"]); s = -1000 * S1["hep"]; bir = np.bincount(bt.argmin(1), minlength=len(SY)) / len(bt) if len(bt) else None; sd = 1000 * bt.std(0) if len(bt) > 4 else np.full(len(SY), np.nan); uy = nA >= 1500
    say(f"   {'site':18}{'maç':>7}{'puan':>7}{'±':>5}{'eski':>7}{'yeni':>7}{'son oran':>10}{'favori':>8}{'piyasa':>8}{'pay':>6}{'birinci':>9}")
    for j in np.argsort(-np.where(uy, s, s - 1e6)): say(f"   {SY[j]:18}{nA[j]:>7}{s[j]:>+7.1f}{2 * sd[j]:>5.1f}{-1000 * S1['eski'][j]:>+7.1f}{-1000 * S1['yeni'][j]:>+7.1f}{-1000 * S1['son'][j]:>+10.1f}{100 * R['fh'][j]:>7.1f}%{100 * R['ort'][j]:>7.1f}%{R['pay'][SY[j]]:>5.1f}%{(f'%{100 * bir[j]:.0f}' if bir is not None else '-'):>9}" + ("" if uy[j] else "  (maçı az)"))
    say("   favori = açılış favorisinin kazanma yüzdesi, piyasa = aynı maçlarda ortak favorinin yüzdesi. Not: geç açan site daha çok bilgiyle açar, açılış saati kayıtlı olmadığı için bunu ayıramıyorum."); say("   Maç türüne göre ilk 3 (en az 300 maç):")
    for ad, e, k in S1["bant"]: nn = [(~np.isnan(A[:, j, 0]) & ok).sum() for j in range(len(SY))]; o = [j for j in np.argsort(e) if nn[j] >= 1500][:3]; say(f"     {ad} ({k} maç): " + ", ".join(f"{SY[j]} {-1000 * e[j]:+.1f}" for j in o))
    if R["LS"]: say("   Lig lig açılışı en isabetli 3 site (en az 120 maç; maç az olduğu için kaba fikir verir):"); [say(f"     {l[:34]:35}{k:>5} maç: " + ", ".join(f"{SY[j]} {-1000 * e[j]:+.0f}" for j in o if e[j] < 9)) for l, k, o, e in R["LS"]]
    AdG, n, w, x0, x1, T0, T1, Z0, Z1, yet = (R[k] for k in ("AdG", "n", "w", "x0", "x1", "T0", "T1", "Z0", "Z1", "yet")); e2, e3 = q95([a[1] for a in SAN["s2"]]), q95([a[1] for a in SAN["s3"]]); ea = q95([a[1] for a in SAN["a2"]])
    def sat(g, es_, z=None): k = n[g].sum(); z = T1[g] if z is None else z; return f"   {'★' if es_ and z >= es_ else ' '} {AdG[g][1]:16} {AdG[g][3]:52} {int(w[g].sum()):>5}/{int(k):<6} %{100 * w[g].sum() / k:5.1f} · açılışa göre normali %{100 * x0[g].sum() / k:.1f}, son orana göre %{100 * x1[g].sum() / k:.1f} · eski {100 * (w[g, 0] - x1[g, 0]) / max(n[g, 0], 1):+.1f} yeni {100 * (w[g, 1] - x1[g, 1]) / max(n[g, 1], 1):+.1f} · güç {z:.1f}"
    gr = R["gercek"]; sn = lambda k, i_: f"şansla ortalama {np.mean([a[i_] for a in SAN[k]]):.0f}" if it else "ölçülüyor"
    say("", "\n2) AÇILIŞTA EN DÜŞÜK KELLY: site hangi sonuca en az ödüyorsa o kazanıyor mu?"); say("   fark = gerçekte gelen − açılış piyasasının beklediği (puan). Artıysa site o sonucu piyasadan iyi görmüş demek"); ix = [g for g, a in enumerate(AdG) if a[2] == "en düşük Kelly"]; say(f"   {'site':18}{'maç':>7}{'kazandı':>9}{'açılış beklentisi':>19}{'fark':>7}{'eski':>7}{'yeni':>7}{'son orana göre':>16}{'güç':>6}")
    for g in sorted(ix, key=lambda g: -T0[g]): k = n[g].sum(); say(f"   {AdG[g][1]:18}{int(k):>7}{100 * w[g].sum() / k:>8.1f}%{100 * x0[g].sum() / k:>18.1f}%{100 * (w[g] - x0[g]).sum() / k:>+7.1f}{100 * (w[g, 0] - x0[g, 0]) / n[g, 0]:>+7.1f}{100 * (w[g, 1] - x0[g, 1]) / n[g, 1]:>+7.1f}{100 * (w[g] - x1[g]).sum() / k:>+16.1f}{T0[g]:>6.1f}{' ★' if ea and T0[g] >= ea else ''}")
    say(f"   Bütün Kelly grupları, iki dönemde de son orandan da iyi çıkan: GERÇEK {gr['s2'][0]} · {sn('s2', 0)} · en güçlüsü {gr['s2'][1]:.1f}, gereken {e2 or 0:.1f}"); u = lambda b: [g for g in np.argsort(-T1) if R["ge"](Z1)[g] and AdG[g][0] == b]
    for g in u(2)[:15]: say(sat(g, e2))
    say("   Ortak karar (kaç site aynı sonuca en düşük Kelly'yi vermiş):"); [say(sat(g, e2)) for g, a in enumerate(AdG) if a[2] == "ortak en düşük Kelly"]
    say("", "\n3) BEKLENMEDİK BİTEN MAÇLARI ORAN DEĞİŞİMİYLE EN BELİRGİN GÖSTEREN SİTE"); say("   Hangi maçın gerçekten manipüle olduğunu bilemeyiz. Beklenmedik bitenlere bakıyorum: kazanması beklenmeyen taraf ve ilk yarıyı geride kapatıp dönen. Ayırma 50 = hiç göstermiyor, 100 = hepsini gösteriyor."); AU, AG = R["AU"], R["AG"]; au = np.array(SAN["au"]) if it else None
    for had in dict.fromkeys(a[0] for a in AU):
        I = [i_ for i_, a in enumerate(AU) if a[0] == had]; es_ = float(np.quantile(((au[:, I] - au[:, I].mean(0)) / au[:, I].std(0)).max(1), .95)) if it >= 5 else None; say(f"   {had}:"); say(f"     {'site':18}{'maç':>7}{'kazanan':>9}{'ayırma':>8}{'aynı maçta piyasa':>19}{'son oran bilinince kalan güç':>30}")
        P_ = lambda i_: (AG[i_, 0] - au[:, i_].mean()) / au[:, i_].std() if it >= 5 else float("nan")
        for i_ in sorted(I, key=lambda i_: -(AG[i_, 0] - (AG[i_, 1] if not np.isnan(AG[i_, 1]) else AG[i_, 0]))): say(f"     {AU[i_][1]:18}{len(AU[i_][2]):>7}{int(AG[i_, 2]):>9}{100 * AG[i_, 0]:>8.1f}{(f'{100 * AG[i_, 1]:.1f}' if not np.isnan(AG[i_, 1]) else '-'):>19}{P_(i_):>+30.1f}{' ★' if es_ and P_(i_) >= es_ else ''}")
    say(f"   Hareket grupları, iki dönemde de son orandan iyi: GERÇEK {gr['s3'][0]} · {sn('s3', 0)} · en güçlüsü {gr['s3'][1]:.1f}, gereken {e3 or 0:.1f}"); [say(sat(g, e3)) for g in u(3)[:20]]; say("   Tek başına düşürdüğünde (piyasa dururken):"); tb = [g for g, a in enumerate(AdG) if a[2] == "tek başına düşürdü" and n[g].sum() >= 40]; [say(sat(g, e3)) for g in sorted(tb, key=lambda g: -T1[g])[:10]]
    if R["LT"]: el = q95(SAN["lz"]); say(f"   Ligler: favori olmayan tarafın oranı %12+ düşünce, son oranın da üstünde kazanan (gereken güç {el or 0:.1f}):"); [say(f"   {'★' if el and R['LZ'][k] >= el else ' '} {R['LT'][k][0][:40]:42}{len(R['LT'][k][1]):>4} kez, kazandı %{100 * R['W'][R['LT'][k][1]].mean():.0f} (son orana göre %{100 * R['e1'][R['LT'][k][1]].mean():.0f}) · güç {R['LZ'][k]:.1f}") for k in np.argsort(-R["LZ"])[:10]]
    say("   Son oranı piyasadan 20+ puan kopuk olduğu için sayılmayan kayıt (maç başladıktan sonra alınmış olabilir): " + (", ".join(f"{k} {v}" for k, v in sorted(R["bozuk"].items(), key=lambda z: -z[1])[:8] if v) or "yok"))
    say("", "\n4) SBOBET VE BET-AT-HOME (ayrıntı: SBOBET.txt, BETATHOME.txt)"); say("   Not: gol kalıplarında (Üst/Alt, KG, skor) 'normali' daha kaba hesaplanıyor, onlara daha temkinli bak."); gr4, n4, y4, e4, QT, Q, g4s = (R[k] for k in ("gr4", "n4", "y4", "e4", "QT", "Q", "g4s")); AD = R["AD"]; kal = R["g4"](Q); ay = np.array([time.strftime("%Y-%m", time.gmtime(t)) for t in X["t"]]); Hm = P1 - P0
    lid = []
    for j, s_ in enumerate(SY):
        v = ~np.isnan(A[:, j, 0]) & ok; x_, y_ = (A[v, j] - P0[v]).ravel(), Hm[v].ravel(); vb = v & ~np.isnan(B[:, j, 0]); z_ = (B[vb, j] - A[vb, j]).ravel(); lid.append(((x_ * y_).sum() / (x_ * x_).sum(), np.corrcoef(z_, Hm[vb].ravel())[0, 1] if vb.sum() > 50 else np.nan, 100 * np.abs(x_).mean(), 100 * np.abs(z_).mean()))
    lid = np.array(lid); sira = lambda v, j: int((v > v[j]).sum()) + 1
    for ki, s_ in enumerate((*IKI, "İKİSİ BİRLİKTE")):
        D = []; d = D.append
        if s_ in SY:
            j = SY.index(s_); o, q = X["O"][s_]; v = ~np.isnan(A[:, j, 0]) & ok; vb = v & ~np.isnan(B[:, j, 0]); h = R["hr"][:, j]; pm = R["pm"]; mo, mc = (1 / o[v]).sum(1) - 1, (1 / q[vb]).sum(1) - 1; F = P0[v].argmax(1); dv = A[v, j] - P0[v]; r_ = np.arange(len(F)); fx, bx = 100 * dv[r_, F].mean(), 100 * dv[:, 1].mean(); oran = lambda m: 100 * np.mean(m); hh = h[vb]; pp = pm[vb]
            d(f"\n   {s_.upper()} · {int(v.sum())} maç"); d(f"     Payı: açılışta %{100 * np.median(mo):.1f}, sonda %{100 * np.median(mc):.1f} · maçların %80'inde açılış payı %{100 * np.quantile(mo, .1):.1f}-{100 * np.quantile(mo, .9):.1f} arası"); d(f"     Açılışı piyasadan ortalama {lid[j, 2]:.2f} puan farklı ({len(SY)} site içinde en farklı {sira(lid[:, 2], j)}.) · favoriyi {fx:+.2f} puan, beraberliği {bx:+.2f} puan, sürprizi {-fx - bx:+.2f} puan farklı görüyor")
            d(f"     Öncü mü: açılışta ayrıldığı tarafa piyasa sonradan {lid[j, 0]:+.2f} kat yaklaşıyor (öncülükte {sira(lid[:, 0], j)}. sıra) · hareketi piyasayla {lid[j, 1]:.2f} benzer (1 = aynı)"); d(f"     Hareket: maçların %{oran(np.abs(hh).max(1) < .002):.0f}'inde oran hiç değişmiyor · ortalama {lid[j, 3]:.2f} puan oynatıyor ({sira(lid[:, 3], j)}. en hareketli) · piyasa %5+ oynarken sabit kaldığı {oran((np.abs(hh) < .01)[np.abs(pp) >= .05]):.0f}% · ters gittiği {oran((np.sign(hh) != np.sign(pp))[(np.abs(pp) >= .03) & (np.abs(hh) >= .03)]):.0f}%")
            sh = np.round(o[v] * 100).astype(int) % 10; d("     Açılış oranı son hanesi: " + " ".join(f"{k}:%{100 * (sh == k).mean():.0f}" for k in range(10))); u_, c_ = np.unique(o[v], axis=0, return_counts=True); z_ = np.argsort(-c_)[:5]; d("     En çok tekrarlanan açılış üçlüsü: " + ", ".join("/".join(f"{t:.2f}" for t in u_[k]) + f" ({c_[k]})" for k in z_))
            Ay = [a for a in sorted(set(ay)) if (v & (ay == a)).sum() >= 150]; f_ = lambda a: (v & (ay == a)); d("     İstikrar, ay ay (pay / piyasadan fark / favoriye bakış): " + " · ".join(f"{a[5:]}: %{100 * np.median((1 / o[f_(a)]).sum(1) - 1):.1f} / {100 * np.abs(A[f_(a), j] - P0[f_(a)]).mean():.2f} / {100 * (A[f_(a), j] - P0[f_(a)])[np.arange(f_(a).sum()), P0[f_(a)].argmax(1)].mean():+.2f}" for a in Ay))
            l_, b_ = lid[j, 0], lid[:, 0]; yr = ["piyasa genelde onun açılışına doğru geliyor, yani açılışı ÖNCÜ" if l_ > np.quantile(b_, .67) else "açılışında ayrıldığında piyasa pek ona gelmiyor, yani fark daha çok KENDİ FİYATLAMASI" if l_ < np.quantile(b_, .33) else "öncülükte orta sıralarda"]; yr.append("piyasayı yakından TAKİP ediyor" if lid[j, 1] > np.nanquantile(lid[:, 1], .67) else "piyasadan BAĞIMSIZ oynatıyor" if lid[j, 1] < np.nanquantile(lid[:, 1], .33) else "hareketi sıradan"); yr += ["favoriye daha az ödüyor (favori seven müşteriden korunma olabilir)"] if fx > .3 else ["sürprize daha az ödüyor (sürpriz kuponlarından korunma olabilir)"] if fx < -.3 else []; gen = lambda q_: np.nanquantile((1 / q_).sum(1), .9) - np.nanquantile((1 / q_).sum(1), .1); gn = np.array([gen(X["O"][z][0]) for z in SY]); yr += ["payını çoğu siteden SABİT tutuyor"] if gn[j] < np.median(gn) else ["payını maçtan maça çoğu siteden ÇOK değiştiriyor"]; d("     Neden (yorum): " + "; ".join(yr) + ".")
            az = np.abs(mo - np.median(mo)); d(f"     Anormal: payı normalinden 4+ puan sapan açılış {int((az > .04).sum())} · piyasadan 8+ puan kopuk açılış {int((np.abs(dv).max(1) > .08).sum())}")
        else: d("\n   İKİSİ BİRLİKTE")
        m4 = q95([a[ki] for a in SAN["m4"]]); mm = g4s == s_; d(f"     Kalıplar: iki dönemde de tutan GERÇEK {int(kal[mm].sum())} · " + (f"şansla ortalama {np.mean([a[ki] for a in SAN['c4']]):.0f}, en çok {max(a[ki] for a in SAN['c4'])}" if it else "ölçülüyor") + f" · tek kalıp için gereken güç {m4 or 0:.1f}"); ix = np.argwhere(kal & mm[:, None]); ix = ix[np.argsort(-QT[ix[:, 0], ix[:, 1]])]; st = [f"     {'★' if m4 and QT[a, b] >= m4 else ' '} {gr4[a][2]} → {AD[b]}: {int(y4[a, :, b].sum())}/{int(n4[a, :, b].sum())} %{100 * y4[a, :, b].sum() / n4[a, :, b].sum():.0f} (normali %{100 * e4[a, :, b].sum() / n4[a, :, b].sum():.0f}) · eski %{100 * y4[a, 0, b] / max(n4[a, 0, b], 1):.0f} yeni %{100 * y4[a, 1, b] / max(n4[a, 1, b], 1):.0f} · güç {QT[a, b]:.1f}" for a, b in ix]
        L.extend(D); L.extend(st[:12] or ["       yok"])
        if s_ in SY: open(f"{C}/{s_.upper().replace('-', '').replace(' ', '')}.txt", "w", encoding="utf-8").write("\n".join(D + st[:400]) + "\n")
    j = int(np.argmin(np.where(uy, S1["hep"], 9))); g = max([g for g, a in enumerate(AdG) if a[2] == "en düşük Kelly"], key=lambda g: T0[g]); I = [i_ for i_, a in enumerate(AU) if a[0] == AU[0][0] and not np.isnan(AG[i_, 1])] if AU else []; k = max(I, key=lambda i_: AG[i_, 0] - AG[i_, 1]) if I else None
    L[3:3] = ["", "KISA CEVAP", f"  1. Açılışta en isabetli: {SY[j]}" + (f" (birinci olma ihtimali %{100 * bir[j]:.0f})" if bir is not None else ""), f"  2. En düşük Kelly'si en çok kazanan: {AdG[g][1]} ({100 * (w[g] - x0[g]).sum() / n[g].sum():+.1f} puan{', ★' if ea and T0[g] >= ea else ', şans sınırını geçmedi' if ea else ''})"] + ([f"  3. Sürprizi piyasadan en belirgin gösteren: {AU[k][1]} (ayırma {100 * AG[k, 0]:.1f}, aynı maçlarda piyasa {100 * AG[k, 1]:.1f})"] if k is not None else []) + [f"  4. Yıldızlı kalıp sayısı: " + ", ".join(f"{s_} {int((kal & (g4s == s_)[:, None] & (QT >= (q95([a[ki] for a in SAN['m4']]) or 99))).sum())}" for ki, s_ in enumerate((*IKI, 'İKİSİ BİRLİKTE')))]
    open(C + "/OZET.txt", "w", encoding="utf-8").write("\n".join(L) + "\n")
    if son or it == 0:
        with open(C + "/GRUPLAR.csv", "w", encoding="utf-8") as f:
            f.write("bolum;site;aile;grup;mac_eski;mac_yeni;kazandi_eski;kazandi_yeni;acilis_bekl_eski;acilis_bekl_yeni;son_bekl_eski;son_bekl_yeni;guc_acilis;guc_son\n")
            for g, a in enumerate(AdG):
                if n[g].sum() >= 40: f.write(";".join([str(a[0]), a[1], a[2], a[3], *(f"{z:.0f}" for z in (*n[g], *w[g])), *(f"{z:.1f}" for z in (*x0[g], *x1[g])), f"{T0[g]:.2f}", f"{T1[g]:.2f}"]) + "\n")


def dosya():
    """bütün sonuçları tek dosyada birleştirir, telefondan indirilecek adresi yazar"""
    K = os.environ.get("K", "/root/Volkano-Sinyal"); a = subprocess.run(["systemctl", "is-active", "acilis-tarama"], capture_output=True, text=True).stdout.strip(); oku = lambda f: open(f"{C}/{f}", encoding="utf-8").read() if os.path.exists(f"{C}/{f}") else "(yok)\n"
    if a in ("active", "activating"): print("DİKKAT: tarama daha BİTMEDİ, bu ara sonuç.")
    import zipfile
    os.makedirs(K + "/static", exist_ok=True); y = K + "/static/acilis_sonuc.zip"
    with zipfile.ZipFile(y, "w", zipfile.ZIP_DEFLATED) as z: [z.write(f"{C}/{f}", f) for f in ("OZET.txt", "SBOBET.txt", "BETATHOME.txt", "GRUPLAR.csv", "ilerleme.txt") if os.path.exists(f"{C}/{f}")]
    print(f"dosya hazır ({os.path.getsize(y) / 1e6:.1f} MB). Telefonda şu adrese gir, iner:\nhttp://178.104.193.71:8080/static/acilis_sonuc.zip")


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "durum"
    if k == "calis":
        try: calis()
        except Exception as ex: yaz("HATA: " + repr(ex)[:300] + " | " + traceback.format_exc()[-700:].replace("\n", " / ")); raise
    elif k == "dur": subprocess.run(["systemctl", "stop", "acilis-tarama"]); print("durduruldu")
    else: {"baslat": baslat, "durum": durum, "dosya": dosya}[k]()
