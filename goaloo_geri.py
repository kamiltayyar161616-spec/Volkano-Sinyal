"""
goaloo_geri.py -- 09.12: GEÇMİŞ 3+ sinyaller için Goaloo maç istatistiği (salt okunur analiz, sistemlere dokunmaz)

Kaynak: www.goaloo.com/match/live-<id>  (robots.txt izinli; /ajax /gf /textlive kullanılmaz)
  -> "Tech Statistics": FT / 1. yarı / 2. yarı ayrı: atak, tehlikeli atak, şut, isabetli, korner, top
Eşleme: ucuz_bot.db iz (3+ Üst, aynı dk dilimi) -> nowgoal.db ng_match (Goaloo ile aynı maç id'si), iki takım adı + ±90 dk
Sonuç: iz.gol_sn (sinyalden sonra ilk gol kaç sn sonra, -1 = gol yok) + skor tablosundan golü atan taraf
Önbellek: data/goaloo_geri.db (tekrar çalıştırınca kaldığı yerden devam eder)

  python3 goaloo_geri.py          -> eksikleri çek (2.5 sn arayla) + analiz
  python3 goaloo_geri.py analiz   -> sadece analiz
  python3 goaloo_geri.py servis   -> 30 dk'da bir yeni biten 3+ sinyal maçlarını çeker (systemd: goaloo-geri)
"""
import html
import json
import os
import re
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime, timezone
from statistics import mean, median

KOK = os.path.dirname(os.path.abspath(__file__))
UDB = os.path.join(KOK, "data", "ucuz_bot.db")
NDB = os.path.join(KOK, "data", "nowgoal.db")
GDB = os.path.join(KOK, "data", "goaloo_geri.db")
URL = "https://www.goaloo.com/match/live-{}"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
BEKLE = 2.5


def gdb():
    c = sqlite3.connect(GDB, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS gst (mid INTEGER PRIMARY KEY, at INTEGER, ok INTEGER, js TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS es (iid INTEGER PRIMARY KEY, mid INTEGER)")
    return c


def sinyaller():
    """3+ sinyaller: her (iid, skor) için ilk 3+ dilimi"""
    u = sqlite3.connect(f"file:{UDB}?mode=ro", uri=True, timeout=30)
    R = u.execute("""SELECT iid, g1, g2, MIN(t), MIN(dk), MAX(mac), MAX(lig), COUNT(*), MIN(gol_sn), MAX(h), MAX(a)
                     FROM iz WHERE sinyal LIKE 'Üst%' GROUP BY iid, g1, g2, t / 60 HAVING COUNT(*) >= 3 ORDER BY MIN(t)""").fetchall()
    SK = {}
    for iid, t, g1, g2 in u.execute("SELECT iid, t, g1, g2 FROM skor ORDER BY t"):
        SK.setdefault(iid, []).append((t, g1, g2))
    u.close()
    S, gor = [], set()
    for iid, g1, g2, t, dk, mac, lig, n, gs, h, a in R:
        if (iid, g1, g2) in gor:
            continue
        gor.add((iid, g1, g2))
        taraf = None                                             # sonraki golü kim attı (skor tablosundan)
        for tt, a1, a2 in SK.get(iid, []):
            if tt > t and (a1, a2) != (g1, g2):
                taraf = "ev" if a1 > g1 else "dep" if a2 > g2 else None
                break
        S.append(dict(iid=iid, g1=g1, g2=g2, t=t, dk=dk or 0, mac=mac or "", lig=lig or "", n=n, gol_sn=gs, h=h, a=a, taraf=taraf))
    return S


def esle(S, c):
    import iddaa_ani as IA
    n = sqlite3.connect(f"file:{NDB}?mode=ro", uri=True, timeout=30)
    E = dict(c.execute("SELECT iid, mid FROM es"))
    for s in S:
        if s["iid"] in E:
            s["mid"] = E[s["iid"]]
            continue
        try:
            ev, dep = s["mac"].split(" - ", 1)
        except ValueError:
            continue
        e, d, ek = IA._norm(ev), IA._norm(dep), IA._ek2(ev) | IA._ek2(dep)
        if not e or not d:
            continue
        bas = s["t"] - 60 * (s["dk"] + (15 if s["dk"] > 45 else 0))
        g1 = datetime.fromtimestamp(bas - 3 * 3600, timezone.utc).strftime("%Y-%m-%d %H:%M")
        g2 = datetime.fromtimestamp(bas + 3 * 3600, timezone.utc).strftime("%Y-%m-%d %H:%M")
        aday = []
        for mid, h_, a_, ko in n.execute("SELECT mid, home, away, kickoff_utc FROM ng_match WHERE replace(kickoff_utc,'T',' ') BETWEEN ? AND ?", (g1, g2)):
            try:
                kt = datetime.fromisoformat(str(ko).replace(" ", "T").replace("Z", "+00:00"))
                kt = kt if kt.tzinfo else kt.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if abs(kt.timestamp() - bas) > 90 * 60 or IA._ek2(h_) | IA._ek2(a_) != ek:
                continue
            hn, an = IA._norm(h_), IA._norm(a_)
            if (e & hn) - IA.GENEL and (d & an) - IA.GENEL:
                aday.append((len(e & hn) + len(d & an), mid))
        aday.sort()
        if aday and (len(aday) == 1 or aday[-1][0] > aday[-2][0]):
            s["mid"] = aday[-1][1]
            c.execute("INSERT OR REPLACE INTO es VALUES (?,?)", (s["iid"], s["mid"]))
    c.commit()
    n.close()


_SAY = re.compile(r"^\d+%?$")


def _int(x):
    try:
        return int(re.sub(r"[^\d]", "", x) or "x")
    except ValueError:
        return None


def coz(s):
    """sayfa -> {"FT": {etiket: (ev, dep)}, "1": {...}, "2": {...}}
    önce sayfadaki <ul id=ftstat/hf1stat/hf2stat/otstat> (stat-title / stat-c), yoksa metin ayrıştırma"""
    D = {}
    for k, sec in (("FT", "ftstat"), ("1", "hf1stat"), ("2", "hf2stat"), ("ET", "otstat")):
        m = re.search(rf'<ul[^>]*id=["\']{sec}["\'][^>]*>(.*?)</ul>', s, re.I | re.S)
        if not m:
            continue
        B = {}
        for row in re.findall(r"<li[^>]*>(.*?)</li>", m.group(1), re.I | re.S):
            ti = re.search(r'class=["\']stat-title["\'][^>]*>(.*?)</span>', row, re.I | re.S)
            nu = [_int(html.unescape(re.sub(r"<[^>]+>", "", x))) for x in re.findall(r'class=["\']stat-c["\'][^>]*>(.*?)</span>', row, re.I | re.S)]
            if ti and len(nu) >= 2 and None not in nu[:2]:
                B[html.unescape(re.sub(r"<[^>]+>", "", ti.group(1))).strip()] = (nu[0], nu[1])
        if B:
            D[k] = B
    if D.get("FT"):
        return D
    s = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", s, flags=re.S)
    T = [html.unescape(x).strip() for x in re.sub(r"<[^>]+>", "|", s).split("|")]
    T = [x for x in T if x]
    try:
        i = T.index("Tech Statistics")
    except ValueError:
        return None
    T = T[i + 1:]
    while T and T[0] in ("FT", "1st Half", "2nd Half", "ET"):
        T = T[1:]
    B, cur, j = [], {}, 0
    while j + 2 < len(T) and _SAY.match(T[j]) and not _SAY.match(T[j + 1]) and _SAY.match(T[j + 2]):
        et = T[j + 1]
        if et in cur:
            B.append(cur); cur = {}
        cur[et] = (int(T[j].rstrip("%")), int(T[j + 2].rstrip("%")))
        j += 3
    if cur:
        B.append(cur)
    if not B:
        return None
    return {k: B[i] for i, k in enumerate(("FT", "1", "2", "ET")) if i < len(B)}


def cek(S, c):
    now = time.time()
    var = {r[0] for r in c.execute("SELECT mid FROM gst WHERE ok=1 OR at > ?", (int(now) - 6 * 3600,))}   # başarısızı 6 sa sonra tekrar dene
    L = sorted({s["mid"] for s in S if s.get("mid") and s["mid"] not in var and now - s["t"] > 3 * 3600})  # maç bitmiş olsun
    print(f"çekilecek {len(L)} maç (~{len(L) * BEKLE / 60:.0f} dk)", flush=True)
    for k, mid in enumerate(L, 1):
        try:
            req = urllib.request.Request(URL.format(mid), headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                st = coz(r.read().decode("utf-8", errors="replace"))
        except Exception as e:
            print("  hata", mid, type(e).__name__, flush=True)
            st = None
        c.execute("INSERT OR REPLACE INTO gst VALUES (?,?,?,?)", (mid, int(time.time()), 1 if st else 0, json.dumps(st)))
        c.commit()
        if k % 25 == 0:
            print(f"  {k}/{len(L)}", flush=True)
        time.sleep(BEKLE)


def _v(st, yari, et):
    x = (st.get(yari) or {}).get(et)
    return x if x else None


def analiz(S, c):
    G = {mid: json.loads(js) for mid, ok, js in c.execute("SELECT mid, ok, js FROM gst") if ok}
    es = sum(1 for s in S if s.get("mid"))
    print(f"\n3+ sinyal: {len(S)} · Goaloo eşleşen: {es} · istatistikli: {sum(1 for s in S if s.get('mid') in G)}")
    R = []
    for s in S:
        st = G.get(s.get("mid"))
        if not st or s["gol_sn"] is None:
            continue
        y = "1" if s["dk"] <= 45 else "2"
        da, at, su, isa, ko = (_v(st, y, k) for k in ("Dangerous attack", "Attack", "Shots", "Shots On Goal", "Corner Kicks"))
        if not da:
            continue
        dk_y = max(1.0, min(45.0, s["dk"] if y == "1" else s["dk"] - 45))   # o yarıda sinyale kadar geçen dk (yarı ortalaması için)
        oy = _v(st, "2" if y == "1" else "1", "Dangerous attack")
        R.append(dict(s, y=y, da=sum(da), da_dk=sum(da) / 45, da_ev=da[0], da_dep=da[1], at=sum(at) if at else None,
                      su=sum(su) if su else None, isa=sum(isa) if isa else None, ko=sum(ko) if ko else None,
                      baski="ev" if da[0] > da[1] * 1.3 else "dep" if da[1] > da[0] * 1.3 else "denk",
                      oran_ft=(sum(da) / sum(oy)) if oy and sum(oy) else None,
                      sonuc="10dk" if 0 <= s["gol_sn"] <= 600 else "geç gol" if s["gol_sn"] > 600 else "gol yok"))
    if not R:
        print("analiz edilecek veri yok"); return

    def ozet(ad, X):
        f = lambda k: [x[k] for x in X if x.get(k) is not None]
        m = lambda L: f"{mean(L):5.1f} / {median(L):5.1f}" if L else "   -"
        print(f"{ad:<9} n={len(X):<4} tehl.atak/dk {m(f('da_dk'))} · şut {m(f('su'))} · isabet {m(f('isa'))} · korner {m(f('ko'))} · dk {m(f('dk'))}")

    print("\n== O YARININ İSTATİSTİĞİ (ort / medyan) — sinyalden sonra gol: 10 dk içinde / daha geç / hiç ==")
    for y in ("1", "2"):
        print(f"-- {y}. yarı sinyalleri --")
        for k in ("10dk", "geç gol", "gol yok"):
            ozet(k, [x for x in R if x["y"] == y and x["sonuc"] == k])

    print("\n== TEHLİKELİ ATAK / DK EŞİĞİ -> gol oranı ==")
    for lo, hi in ((0, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 2.5), (2.5, 9)):
        X = [x for x in R if lo <= x["da_dk"] < hi]
        if X:
            g10 = sum(x["sonuc"] == "10dk" for x in X); g = sum(x["sonuc"] != "gol yok" for x in X)
            print(f"{lo:.1f}-{hi:.1f}: n={len(X):<4} 10 dk içinde gol %{100 * g10 // len(X):<3} · maçta gol %{100 * g // len(X)}")

    print("\n== İSABETLİ ŞUT (o yarı) -> gol oranı ==")
    for lo, hi in ((0, 2), (2, 4), (4, 6), (6, 99)):
        X = [x for x in R if x["isa"] is not None and lo <= x["isa"] < hi]
        if X:
            g10 = sum(x["sonuc"] == "10dk" for x in X); g = sum(x["sonuc"] != "gol yok" for x in X)
            print(f"{lo}-{hi - 1 if hi < 99 else '+'}: n={len(X):<4} 10 dk içinde gol %{100 * g10 // len(X):<3} · maçta gol %{100 * g // len(X)}")

    print("\n== BASKI YAPAN TARAF (o yarıda tehl. atak 1.3x fazla) golü attı mı ==")
    X = [x for x in R if x["taraf"] and x["baski"] != "denk"]
    if X:
        print(f"n={len(X)} · baskı yapan attı %{100 * sum(x['baski'] == x['taraf'] for x in X) // len(X)}")
    D = [x for x in R if x["taraf"] and x["baski"] == "denk"]
    print(f"denk baskılı maçlarda gol: {len(D)}")

    print("\n== SKOR DURUMU ==")
    for ad, k in (("berabere", lambda x: x["g1"] == x["g2"]), ("1 fark", lambda x: abs(x["g1"] - x["g2"]) == 1), ("2+ fark", lambda x: abs(x["g1"] - x["g2"]) >= 2)):
        X = [x for x in R if k(x)]
        if X:
            print(f"{ad:<9} n={len(X):<4} 10 dk gol %{100 * sum(x['sonuc'] == '10dk' for x in X) // len(X):<3} · maçta gol %{100 * sum(x['sonuc'] != 'gol yok' for x in X) // len(X)}")


def servis():
    while True:
        try:
            c = gdb()
            S = sinyaller()
            esle(S, c)
            cek(S, c)
            c.close()
        except Exception as e:
            print("tur hatası:", type(e).__name__, str(e)[:150], flush=True)
        time.sleep(1800)


if __name__ == "__main__":
    if "servis" in sys.argv:
        servis()
    c = gdb()
    S = sinyaller()
    esle(S, c)
    if "analiz" not in sys.argv:
        cek(S, c)
    analiz(S, c)
