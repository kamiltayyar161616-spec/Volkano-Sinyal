"""30.12 kullanıcı: Volkano ve iddaa HANGİ BÜRODAN GERİDE KALIYOR? NowGoal'daki BÜTÜN bürolar (33 ile sınırlı değil), geçmiş maçlar.
SAHA'nın hiçbir dosyasını/veritabanını DEĞİŞTİRMEZ (salt okunur açar). Kendi indirdiği: /root/geride/ham.db
Kaynak: NowGoal 1x2 dosyası (her büronun her oran değişikliği, dakikalı) + vk_seri.db (Volkano'ya BAKTIĞIMIZ anlar) + iddaa_yuzde.db (iddaa'ya BAKTIĞIMIZ anlar, 25.12'den beri; NowGoal'daki iddaa donuk çıktı, kullanılmıyor)
Sinyal: büro son W dk'da bir tarafın oranını en az D düşürdü, hedef (Volkano/iddaa) aynı sürede kıpırdamadı (±%1).
Sonra: hedef de düşürdü mü (takip), yoksa yükseltti mi (ters); o an hedefte oynasaydık ne olurdu.
  python3 geride.py dene          5 maçla deneme
  python3 geride.py indir 1500    en yeni 1500 maç (maç arası 1 sn)
  python3 geride.py rapor"""
import gzip, json, os, re, shutil, sqlite3, sys, time, unicodedata, urllib.request
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median

KOK = os.environ.get("KOK", "/root/Volkano-Sinyal"); K = os.path.join(KOK, "data")
EV = os.environ.get("EV", "/root/geride"); HAM = os.path.join(EV, "ham.db")
W = 60 * 60; D = .03; KIP = .01; TAKIP = .015; VERGI = .12; ARA_SN = 1.0; EN_AZ = 100
GMT8 = timezone(timedelta(hours=8))
ro = lambda p: sqlite3.connect(f"file:{os.path.join(K, p)}?mode=ro", uri=True, timeout=60)


def ts(x):
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def gecerli(v):
    return len(v) == 3 and min(v) > 1 and .9 < sum(1 / x for x in v) < 1.45


def uc(v):
    try:
        v = json.loads(v) if isinstance(v, str) else v
        if isinstance(v, dict):
            v = v.get("1") if isinstance(v.get("1"), dict) else v
            v = v.get("") if isinstance(v.get(""), dict) else v
            v = [v.get("1"), v.get("X"), v.get("2")]
            v = [x.get("od") if isinstance(x, dict) else x for x in v]
        v = [float(x) for x in v[:3]]
        return v if gecerli(v) else None
    except Exception:
        return None


def power(o):
    q = [1 / x for x in o]; lo, hi = .5, 2.
    for _ in range(35):
        m = (lo + hi) / 2
        if sum(v ** m for v in q) > 1: lo = m
        else: hi = m
    p = [v ** ((lo + hi) / 2) for v in q]; t = sum(p)
    return [v / t for v in p]


def coz(body):
    """-> {büro adı: ([t...], [[1,X,2]...])}  saatler GMT+8"""
    gm = re.search(r"var game=Array\((.*?)\);", body, re.S); dm = re.search(r"var gameDetail=Array\((.*?)\);", body, re.S)
    if not gm or not dm: return {}
    det = dict(x.split("^", 1) for x in re.findall(r'"([^"]*)"', dm.group(1)) if "^" in x); out = {}
    for row in re.findall(r'"([^"]*)"', gm.group(1)):
        f = row.split("|")
        if len(f) < 21: continue
        h = []
        for e in det.get(f[1], "").split(";"):
            g = e.split("|")
            if len(g) < 8: continue
            try:
                mo, r = g[3].split("-"); dd, hm = r.split(" "); hh, mi = hm.split(":")
                o = [float(g[0]), float(g[1]), float(g[2])]
                if gecerli(o): h.append((datetime(int(g[7]), int(mo), int(dd), int(hh), int(mi), tzinfo=GMT8).timestamp(), o))
            except (ValueError, IndexError): continue
        ad = f[2].strip()
        if h and (ad not in out or len(h) > len(out[ad][0])):
            h.sort(key=lambda z: z[0]); out[ad] = ([z[0] for z in h], [z[1] for z in h])
    return out


def volkano():
    V = defaultdict(list); c = ro("oto_tahmin/vk_seri.db")
    tb = {t for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ("s", "son"):
        if t in tb:
            for mid, at, vk in c.execute(f"SELECT mid, at, vk FROM {t}"):
                o = uc(vk)
                if o: V[int(mid)].append((ts(at), o))
    for v in V.values(): v.sort(key=lambda z: z[0])
    return V


def iddaa():
    """mid -> [(t, [1,X,2])] kendi iddaa kaydımız; eşleştirme: kars.db + noww.db, yoksa aynı saat + takım adı"""
    c = ro("iddaa_yuzde.db"); Y = defaultdict(list); E = {}
    for i, t, js in c.execute("SELECT iid, t, js FROM snap ORDER BY iid, t"):
        o = next(([x[2].get(q, [0, 0])[1] for q in "123"] for x in json.loads(js).values() if x[0] == 1), None)
        if o and all(o) and gecerli(o): Y[i].append((t, o))
    for p, q in (("noww.db", "SELECT iid, mid FROM k WHERE mid IS NOT NULL"), ("iyms_kars/kars.db", "SELECT i, mid FROM k WHERE i IS NOT NULL")):
        try: E.update(ro(p).execute(q).fetchall())
        except Exception as e: print(p, str(e)[:60])
    f = lambda x: {w for w in re.sub("[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", str(x).lower().replace("ı", "i")).encode("ascii", "ignore").decode()).split() if len(w) > 3}
    g = defaultdict(list)
    for m, h, a, k in ro("nowgoal.db").execute("SELECT mid, home, away, kickoff_utc FROM ng_match WHERE kickoff_utc >= '2026-12-24' AND home IS NOT NULL"): g[ts(k)].append((m, f(h), f(a)))
    for i, h, a, k in c.execute("SELECT iid, ev, dep, ko FROM mac"):
        if i not in E:
            u = [z[0] for z in g.get(k, []) if z[1] & f(h) and z[2] & f(a)]
            if len(u) == 1: E[i] = u[0]
    return {int(E[i]): v for i, v in Y.items() if i in E}


def sonuclar():
    return {int(m): (h, a, ts(k)) for m, h, a, k in ro("nowgoal.db").execute("SELECT mid, ft_h, ft_a, kickoff_utc FROM ng_match WHERE ft_h IS NOT NULL AND kickoff_utc IS NOT NULL")}


def adres():
    s = open(os.path.join(KOK, "nowgoal.py"), encoding="utf-8").read()
    return re.search(r'^ODDS_JS_URL\s*=\s*"([^"]+)"', s, re.M).group(1)


def indir(n):
    os.makedirs(EV, exist_ok=True); h = sqlite3.connect(HAM, timeout=60)
    h.execute("CREATE TABLE IF NOT EXISTS h (mid INTEGER PRIMARY KEY, t REAL, b BLOB)")
    var = {m for (m,) in h.execute("SELECT mid FROM h")}; S = sonuclar(); V = volkano()
    L = sorted((m for m in V if m in S), key=lambda m: -S[m][2])[:n]; L = [m for m in dict.fromkeys(L + [m for m in iddaa() if m in S]) if m not in var]
    print(f"Volkano serisi olan sonuçlu maç {sum(m in S for m in V)} · indirilecek {len(L)}", flush=True)
    url = adres(); hata = ok = 0
    for i, m in enumerate(L, 1):
        if shutil.disk_usage(EV).free < 3e9: print("disk 3 GB altına indi, durdum"); break
        try:
            r = urllib.request.Request(url.format(mid=m), headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36", "Referer": "https://www.nowgoal.net/"})
            with urllib.request.urlopen(r, timeout=25) as f: b = f.read()
            if b[:2] == b"\x1f\x8b": b = gzip.decompress(b)
            h.execute("INSERT OR REPLACE INTO h VALUES (?,?,?)", (m, time.time(), gzip.compress(b))); h.commit(); hata = 0; ok += 1
        except Exception as e:
            hata += 1; print(m, "HATA", str(e)[:90], flush=True)
            if hata >= 8: print("üst üste 8 hata, durdum (NowGoal'u zorlamıyorum)"); break
            time.sleep(5)
        if i % 100 == 0: print(f"{i}/{len(L)} · {os.path.getsize(HAM)/1e6:.0f} MB", flush=True)
        time.sleep(ARA_SN)
    print("indirme bitti, inen", ok, flush=True)


def an(s, t):
    i = bisect_right(s[0], t) - 1
    return s[1][i] if i >= 0 else None


def olc(H, zaman, son_t, B):
    """H: hedef serisi, zaman: bakılacak anlar, B: büro serisi -> her taraf için İLK sinyal (taraf, t, hedef oranı, takip, ters, dk)"""
    out, g = [], set()
    for t in zaman:
        if len(g) == 3: break
        b1 = an(B, t); b0 = an(B, t - W); h1 = an(H, t); h0 = an(H, t - W)
        if not (b1 and b0 and h1 and h0) or b1 is b0: continue
        for s in range(3):
            if s in g or b1[s] > b0[s] * (1 - D) or abs(h1[s] / h0[s] - 1) > KIP: continue
            g.add(s); i = bisect_right(H[0], t); dk = yon = None
            for tt, o in zip(H[0][i:], H[1][i:]):
                if tt > son_t: break
                if o[s] <= h1[s] * (1 - TAKIP): yon, dk = 1, (tt - t) / 60; break
                if o[s] >= h1[s] * (1 + TAKIP): yon, dk = -1, (tt - t) / 60; break
            out.append((s, t, h1[s], yon, dk))
    return out


def rapor():
    S = sonuclar(); V = volkano(); I = iddaa(); h = sqlite3.connect(f"file:{HAM}?mode=ro", uri=True)
    R = {"VOLKANO": defaultdict(list), "iddaa": defaultdict(list)}; G = {"VOLKANO": defaultdict(list), "iddaa": defaultdict(list)}
    nm = nb = nid = 0; NB = defaultdict(int)
    for mid, b in h.execute("SELECT mid, b FROM h").fetchall():
        if mid not in S: continue
        a, d, ko = S[mid]; r = 0 if a > d else 1 if a == d else 2
        X = {}
        for ad, (T, O) in coz(gzip.decompress(b).decode("utf-8", "replace")).items():
            j = bisect_right(T, ko)
            if j: X[ad] = (T[:j], O[:j])
        if len(X) < 10: continue
        nm += 1; nb += len(X)
        for ad in X: NB[ad] += 1
        pin = X.get("Pinnacle")
        if pin: adil = power(pin[1][-1])
        else: P = [power(x[1][-1]) for x in X.values()]; adil = [median(p[i] for p in P) for i in range(3)]
        HD = {}
        v = [z for z in V.get(mid, []) if z[0] < ko]
        if len(v) > 1: HD["VOLKANO"] = (([z[0] for z in v], [z[1] for z in v]), [z[0] for z in v])
        ia = next((x for x in X if x.lower().startswith("iddaa")), None)
        v = [z for z in I.get(mid, []) if z[0] < ko]
        if len(v) > 1: HD["iddaa"] = (([z[0] for z in v], [z[1] for z in v]), [z[0] for z in v]); nid += 1
        for hd, (H, zm) in HD.items():
            ortak = {}
            for ad, B in X.items():
                if ad == ia: continue
                Z = zm or [t + 120 for t in B[0] if t + 120 < ko]
                for s, t, o, yon, dk in olc(H, Z, ko, B):
                    R[hd][ad].append((ko, o, adil[s], s == r, yon, dk)); ortak.setdefault(s, []).append((t, ad))
            # kaç büro birden: aynı taraf için W içinde kaçıncı büro
            for s, L in ortak.items():
                L.sort()
                for kac in (1, 3, 5, 10, 20, 40):
                    for i in range(kac - 1, len(L)):
                        t = L[i][0]
                        if t - L[i - kac + 1][0] > W: continue
                        h1, h0 = an(H, t), an(H, t - W)
                        if not (h1 and h0) or abs(h1[s] / h0[s] - 1) > KIP: continue
                        yon = None
                        for tt, o in zip(H[0], H[1]):
                            if tt <= t: continue
                            if o[s] <= h1[s] * (1 - TAKIP): yon = 1; break
                            if o[s] >= h1[s] * (1 + TAKIP): yon = -1; break
                        G[hd][kac].append((ko, h1[s], adil[s], s == r, yon, None)); break
    print(f"maç {nm} · maç başına büro {nb/max(nm,1):.0f} · farklı büro {len(NB)} · iddaa serisi olan {nid}")
    print(f"Sinyal: büro son {W//60} dk'da ≥%{100*D:.0f} düşürdü, hedef ±%{100*KIP:.0f} içinde kaldı. Takip/ters = hedef sonra ≥%{100*TAKIP:.1f} düşürdü/yükseltti.")
    kos = sorted(S[m][2] for (m,) in h.execute("SELECT mid FROM h") if m in S); kes = kos[len(kos) // 2] if kos else 0

    def sat(ad, L, vergi):
        n = len(L); tk = 100 * sum(x[4] == 1 for x in L) / n; tr = 100 * sum(x[4] == -1 for x in L) / n
        dk = [x[5] for x in L if x[4] == 1 and x[5] is not None]
        ev = 100 * sum((x[1] - 1) * (1 - vergi) * x[2] - (1 - x[2]) for x in L) / n
        roi = lambda Z: 100 * sum((x[1] - 1) * (1 - vergi) if x[3] else -1 for x in Z) / len(Z) if Z else 0
        u = [x for x in L if x[1] < 3.5]
        print(f"{ad[:20]:20}{n:5} takip%{tk:3.0f} ters%{tr:3.0f} {f'{median(dk):5.0f}dk' if dk else '      -'} | değer{ev:+6.1f}% | sonuç{roi(L):+6.1f}% ({roi([x for x in L if x[0]<kes]):+.0f}/{roi([x for x in L if x[0]>=kes]):+.0f}) | <3.50: {len(u)} {roi(u):+.0f}%")

    for hd, vergi in (("VOLKANO", VERGI), ("iddaa", 0)):
        L = [(ad, x) for ad, x in R[hd].items() if len(x) >= (EN_AZ if nm > 300 else 1)]
        net = lambda x: (sum(z[4] == 1 for z in x) - sum(z[4] == -1 for z in x)) / len(x) - 1 / len(x) ** .5
        L.sort(key=lambda z: -net(z[1])); w = "vergili" if vergi else "vergisiz"
        print(f"\n== {hd} KİMDEN GERİDE ({w}) · en az {EN_AZ} sinyalli {len(L)} büro · ilk 20")
        for ad, x in L[:20]: sat(ad, x, vergi)
        print("-- bilinenler")
        for ad, x in L[20:]:
            if ad.lower().replace(" ", "") in ("pinnacle", "bet365", "1xbet", "sbobet", "crown", "betfair", "betfairexchange", "williamhill", "bwin", "unibet"): sat(ad, x, vergi)
        print("-- aynı anda kaç büro düşürdü")
        for kac in (1, 3, 5, 10, 20, 40):
            if len(G[hd][kac]) >= (20 if nm > 300 else 1): sat(f"≥{kac} büro", G[hd][kac], vergi)
    v = [len(V[m]) for m in V if m in S]; print(f"Volkano: maç başına ortanca {median(v) if v else 0:.0f} kayıt")


if __name__ == "__main__":
    a = sys.argv[1:] or ["dene"]
    if a[0] == "dene": indir(5); rapor()
    elif a[0] == "indir": indir(int(a[1])); rapor()
    else: rapor()
