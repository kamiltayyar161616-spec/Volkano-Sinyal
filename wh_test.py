"""SADECE OKUR. William Hill News skor tahminleri geçmişte ne kazandırırdı?  python3 /root/wh_test.py
Tahmin: news.williamhill.com yazıları ("Prediction: ... Burnley 0-2 Chelsea") · Sonuç + piyasa ortalama oranı: football-data.co.uk
Skor tahmininden iki bahis çıkar: taraf (1/X/2) ve 2.5 Alt/Üst. Vergi: kârın %12'si. Sayfalar arası 1 sn, en çok 2000 yazı, önbellek /root/wh_cache."""
import csv, hashlib, html, io, math, os, re, sys, time, unicodedata, urllib.error, urllib.request, urllib.robotparser
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from statistics import mean
KOK = os.environ.get("WH_KOK", "https://news.williamhill.com")
FD = os.environ.get("FD_KOK", "https://www.football-data.co.uk/mmz4281")
CACHE = os.environ.get("WH_CACHE", "/root/wh_cache"); os.makedirs(CACHE, exist_ok=True)
ARA, EN_COK = float(os.environ.get("WH_ARA", 1)), 2000
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/120.0 Safari/537.36"}
LIG, SEZON = ("E0", "E1", "E2", "E3", "EC", "SC0", "D1", "SP1", "I1", "F1"), ("1920", "2021", "2122", "2223", "2324", "2425", "2526", "2627")


def al(u, omur=10 ** 9):
    f = os.path.join(CACHE, hashlib.md5(u.encode()).hexdigest())
    if os.path.exists(f) and time.time() - os.path.getmtime(f) < omur:
        return open(f, encoding="utf-8").read()
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
        t = r.read().decode("utf-8", "replace")
    open(f, "w", encoding="utf-8").write(t); time.sleep(ARA)
    return t


# ---------- yazı adresleri
def adresler():
    rp = urllib.robotparser.RobotFileParser()
    try:
        rob = al(KOK + "/robots.txt", 86400)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            sys.exit(f"William Hill sunucuya izin vermiyor ({e.code}); zorlamıyoruz.")
        rob = ""
    rp.parse(rob.splitlines())
    izin = lambda u: rp.can_fetch(UA["User-Agent"], u)
    sira, gor, out = re.findall(r"(?im)^sitemap:\s*(\S+)", rob) or [KOK + "/sitemap_index.xml"], set(), []
    while sira and len(gor) < 80:
        u = sira.pop(0)
        if u in gor:
            continue
        gor.add(u)
        try:
            t = al(u, 86400)
        except Exception as e:
            print("  site haritası okunamadı:", u, repr(e)[:80]); continue
        L = [html.unescape(x.strip()) for x in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>", t, re.S)]
        if "<sitemapindex" in t:
            sira += [x for x in L if not re.search(r"author|categor|tag|image|video|page-sitemap", x)]
        else:
            out += [x for x in L if "/football/" in x and re.search(r"prediction|betting-tips", x) and izin(x)]
    if not out:                                                # site haritası yoksa kategori sayfaları
        for n in range(1, 41):
            u = f"{KOK}/football/premier-league/" + (f"page/{n}/" if n > 1 else "")
            if not izin(u):
                break
            try:
                t = al(u, 86400)
            except Exception as e:
                print("  kategori sayfası bitti/okunamadı:", n, repr(e)[:70]); break
            Y = [x for x in re.findall(r'href="([^"#?]+)"', t) if "/football/" in x and re.search(r"prediction|betting-tips", x)]
            out += [x if x.startswith("http") else KOK + x for x in Y]
    return list(dict.fromkeys(out))


AY = {a: i + 1 for i, a in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def tarih(u, t):
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?-([a-z]{3})[a-z]*-(20\d\d)", u)        # v2: önce adresteki maç günü
    if m and m[2] in AY:
        try:
            return datetime(int(m[3]), AY[m[2]], int(m[1])) - timedelta(days=1)
        except ValueError:
            pass
    m = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d\d-\d\d)', t) or re.search(r'article:published_time"\s+content="(\d{4}-\d\d-\d\d)', t)
    if m:
        return datetime.strptime(m[1], "%Y-%m-%d")
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?-([a-z]{3})[a-z]*-(20\d\d)", u)
    return datetime(int(m[3]), AY[m[2]], int(m[1])) - timedelta(days=2) if m and m[2] in AY else None


def satirlar(t):
    t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", t)
    t = re.sub(r"(?i)<(/?(p|div|li|h\d|ul|ol|section|article|tr|td)|br)\b[^>]*>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ").replace("–", "-").replace("’", "'")
    return [re.sub(r"\s+", " ", x).strip() for x in t.split("\n")]


SKOR = re.compile(r"([A-Za-z][A-Za-z&'\. ]{2,32}?)\s(\d{1,2})\s?-\s?(\d{1,2})\s([A-Za-z][A-Za-z&' ]{2,32})")


def tahminler(t):
    out = {}
    for s in satirlar(t):
        if "rediction" not in s or len(s) > 400:
            continue
        s = s[s.rfind("rediction"):]
        for par in re.split(r"[,|:;]", re.sub(r"\([^)]*\)", " ", s)):
            m = SKOR.search(" " + par.strip())
            if m and int(m[2]) < 10 and int(m[3]) < 10:
                out[(m[1].strip(), m[4].strip())] = (int(m[2]), int(m[3]))
    return [(e, d, *g) for (e, d), g in out.items()]


# ---------- sonuçlar
TA = {"man united": "manchester united", "man utd": "manchester united", "man city": "manchester city", "nott'm forest": "nottingham forest",
      "spurs": "tottenham hotspur", "tottenham": "tottenham hotspur", "wolves": "wolverhampton", "wolverhampton wanderers": "wolverhampton",
      "sheffield weds": "sheffield wednesday", "qpr": "queens park rangers", "west brom": "west bromwich albion", "psg": "paris sg", "paris saint germain": "paris sg",
      "hibs": "hibernian", "hearts": "heart of midlothian", "mk dons": "milton keynes dons", "ath madrid": "atletico madrid", "ath bilbao": "athletic bilbao", "inter milan": "inter", "ac milan": "milan"}


def nz(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", " ").replace(".", " ")
    s = " ".join(w for w in s.split() if w not in ("fc", "afc", "cf"))
    s = TA.get(s, s).replace("'", "")
    return s


def benz(a, b):
    a, b = nz(a), nz(b)
    if a == b:
        return 1.0
    A, B = a.split(), b.split()
    if set(A) <= set(B) or set(B) <= set(A):
        return 0.92 if A[0] == B[0] else 0.7
    if A[0] in ("manchester", "sheffield", "bristol") and A[0] == B[0]:
        return 0.0
    return SequenceMatcher(None, a, b).ratio() * 0.95


def fikstur():
    M = []
    for sz in SEZON:
        for lg in LIG:
            try:
                t = al(f"{FD}/{sz}/{lg}.csv", 86400 if sz == SEZON[-1] else 10 ** 9)
            except Exception as e:
                print(f"  sonuç dosyası yok: {sz}/{lg}", repr(e)[:60]); continue
            for r in csv.DictReader(io.StringIO(t.lstrip("\ufeff"))):
                r = {(k or "").lstrip("ï»¿"): v for k, v in r.items()}
                try:
                    g = datetime.strptime(r["Date"], "%d/%m/%Y" if len(r["Date"]) > 8 else "%d/%m/%y")
                    f = lambda k: float(r[k]) if r.get(k) else None
                    M.append(dict(g=g, lig=lg, ev=r["HomeTeam"], dep=r["AwayTeam"], h=int(r["FTHG"]), a=int(r["FTAG"]), o=(f("AvgH"), f("AvgD"), f("AvgA")), ou=(f("Avg>2.5"), f("Avg<2.5"))))
                except (KeyError, ValueError, TypeError):
                    continue
    return M


def bul(e, d, g, M):
    en = None
    for m in M:
        if -1 <= (m["g"] - g).days <= 5:
            s = min(benz(e, m["ev"]), benz(d, m["dep"]))
            if s >= 0.72 and (en is None or s > en[0]):
                en = (s, m)
    return en and en[1]


def ozet(ad, B):
    """B: (tarih, tuttu, oran, piyasa olasılığı, [diğer yönler: (tuttu, oran)])"""
    if len(B) < 5:
        print(f"  {ad:34} {len(B):4} bahis, yetersiz"); return
    B = sorted(B, key=lambda b: b[0]); y = len(B) // 2
    net = lambda k, o: (o - 1) * .88 if k else -1
    roi = lambda L: 100 * mean(net(b[1], b[2]) for b in L)
    w, p = sum(b[1] for b in B), sum(b[3] for b in B); v = sum(b[3] * (1 - b[3]) for b in B)
    ters = [net(k, o) for b in B for k, o in b[4]]
    print(f"  {ad:34} {len(B):4} · tuttu %{100*w/len(B):.0f} / piyasa %{100*p/len(B):.0f} (z {(w-p)/math.sqrt(v):+.1f}) · vergisiz {100*mean((b[2] if b[1] else 0)-1 for b in B):+.0f}% · "
          f"VERGİLİ {roi(B):+.0f}% ({roi(B[:y]):+.0f}/{roi(B[y:]):+.0f})" + (f" · tersi {100*mean(ters):+.0f}%" if ters else ""))


def main():
    A = adresler(); print(f"tahmin yazısı {len(A)} (en yeni {EN_COK} okunur)")
    yil = lambda u: (re.findall(r"20\d\d", u) or ["0"])[-1]
    A = sorted(A, key=yil, reverse=True)[:EN_COK]; ESKI = set(A[:500])      # ilk testte okunan 500 yazı
    M = fikstur(); print(f"sonuç dosyasında maç {len(M)}")
    T, YER, bos, eslesmeyen, hata = {}, {}, 0, [], 0
    for i, u in enumerate(A):
        try:
            t = al(u)
        except Exception as e:
            hata += 1
            if getattr(e, "code", 0) in (403, 429):
                print("  site durdurdu:", e.code, "- eldekiyle devam"); break
            continue
        g, P = tarih(u, t), tahminler(t)
        if not P or not g:
            bos += 1; continue
        for e, d, x, y in P:
            m = bul(e, d, g, M)
            if m:
                T.setdefault((m["g"], m["ev"]), (m, x, y)); YER.setdefault((m["g"], m["ev"]), u in ESKI)
            else:
                eslesmeyen.append(f"{g:%d.%m.%y} {e} {x}-{y} {d}")
        if i % 50 == 49:
            print(f"  {i+1} yazı · {len(T)} maç", flush=True)
    print(f"okunan yazı {len(A)-hata} · skor bulunmayan {bos} · eşleşen maç {len(T)} · eşleşmeyen tahmin {len(eslesmeyen)} (örnek: {'; '.join(eslesmeyen[:4])})")
    if not T:
        return
    S = list(T.values()); gun = sorted(m["g"] for m, _, _ in S)
    print(f"dönem {gun[0]:%d.%m.%Y} - {gun[-1]:%d.%m.%Y} · ligler {', '.join(f'{l} {sum(m[0]["lig"] == l for m in S)}' for l in LIG if any(m[0]['lig'] == l for m in S))}")
    print(f"tam skor tuttu {sum((m['h'], m['a']) == (x, y) for m, x, y in S)}/{len(S)} (%{100*mean((m['h'], m['a']) == (x, y) for m, x, y in S):.1f})")
    yon = lambda h, a: 0 if h > a else 1 if h == a else 2
    R, U, F = {0: [], 1: [], 2: []}, {0: [], 1: []}, []
    for m, x, y in S:
        if all(m["o"]):
            q = [1 / o for o in m["o"]]; k, s = yon(x, y), yon(m["h"], m["a"])
            R[k].append((m["g"], s == k, m["o"][k], q[k] / sum(q), []))
            f = min(range(3), key=lambda i: m["o"][i])
            F.append((m["g"], s == f, m["o"][f], q[f] / sum(q), [], k == f))
        if all(m["ou"]):
            q = [1 / o for o in m["ou"]]; k, s = 0 if x + y > 2 else 1, 0 if m["h"] + m["a"] > 2 else 1
            U[k].append((m["g"], s == k, m["ou"][k], q[k] / sum(q), [(s != k, m["ou"][1 - k])]))
    print("\n== MAÇ SONUCU (tahmin edilen skorun tarafı)")
    ozet("hepsi", R[0] + R[1] + R[2]); ozet("ev sahibi dediği", R[0]); ozet("beraberlik dediği", R[1]); ozet("deplasman dediği", R[2])
    H = [b for k in R for b in R[k]]
    ozet("piyasa favorisiyle aynı", [f[:5] for f in F if f[5]]); ozet("oran 2.00 altı", [b for b in H if b[2] < 2]); ozet("oran 2.00 - 3.50", [b for b in H if 2 <= b[2] < 3.5]); ozet("oran 3.50 üstü", [b for b in H if b[2] >= 3.5])
    print("  -- karşılaştırma"); ozet("aynı maçlarda hep favori", [f[:5] for f in F])
    print("\n== 2.5 ALT / ÜST (tahmin edilen skordan)")
    ozet("hepsi", U[0] + U[1]); ozet("Üst dediği", U[0]); ozet("Alt dediği", U[1])
    print("\n== ASIL SINAV: ilk testte OKUNMAYAN yazılar")
    yeni = lambda L: [b for b, k in L if not YER[k]]
    Z = {0: [], 1: [], 2: []}
    for k3, (m, x, y) in T.items():
        if all(m["o"]):
            q = [1 / o for o in m["o"]]; k = yon(x, y); Z[k].append(((m["g"], yon(m["h"], m["a"]) == k, m["o"][k], q[k] / sum(q), []), k3))
    ozet("beraberlik dediği (karar satırı)", yeni(Z[1])); ozet("ev sahibi dediği", yeni(Z[0])); ozet("deplasman dediği", yeni(Z[2]))
    print("\nKural (baştan): en az 100 bahis, z ≥ 2, vergiden sonra artı ve iki yarıda da artı. (eski/yeni) parantez içinde.")


if __name__ == "__main__":
    main()
