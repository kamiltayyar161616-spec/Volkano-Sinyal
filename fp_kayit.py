"""09.12 kullanıcı: ForzaPitch (forzapitch.com/matches) — Poisson + Dixon-Coles + Elo modeli, ~170 lig, maç başına 1/X/2 ihtimali.
Not: model Avrupa liglerinde bahis oranlarını ~%80 ağırlıkla kullanıyor (kendi SSS'si) — küçük liglerde daha bağımsız.
ARKA PLANDA kayıt (arb-para turunda, saatte bir tek istek). robots.txt: User-agent * Allow /.
Sonuç NowGoal (arb_ek.ng_skor). Karne:  python3 fp_kayit.py"""
import html
import re
import sqlite3
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import arb_para as A

URL = "https://forzapitch.com/matches"
ARALIK = 3600
CET = timezone(timedelta(hours=1))
_son = [0]
AY = {m: i + 1 for i, m in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September",
                                      "October", "November", "December"))}


def db(c):
    c.execute("""CREATE TABLE IF NOT EXISTS fp (key TEXT PRIMARY KEY, ko INTEGER, ev TEXT, dep TEXT, p1 REAL, px REAL, p2 REAL,
                 sp1 REAL, spx REAL, sp2 REAL, t1 INTEGER, t2 INTEGER, fh INTEGER, fa INTEGER)""")


def oku():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as f:
        s = f.read().decode("utf-8", "replace")
    b = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", s, flags=re.S)
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", b)))
    m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) (\d\d), (\d{4})", t)
    gun = datetime(int(m.group(3)), AY[m.group(1)], int(m.group(2))) if m else datetime.now(CET)
    P = r"\s*(?:\|\s*)+"
    rx = re.compile(r"(\d\d):(\d\d)" + P + r"([^|]+?)" + P + r"([^|]+?)" + P + r"1" + P + r"([\d.]+)%" + P + r"X" + P + r"([\d.]+)%" + P + r"2" + P + r"([\d.]+)%")
    out, gor = [], set()
    for x in rx.finditer(t):
        hh, mm, ev, dep = int(x.group(1)), int(x.group(2)), x.group(3).strip(), x.group(4).strip()
        ko = int(datetime(gun.year, gun.month, gun.day, hh, mm, tzinfo=CET).timestamp())
        k = f"{ev}|{dep}|{ko}"
        if k in gor:
            continue                      # aynı maç "My leagues" ve lig bloğunda iki kez geçebilir
        gor.add(k)
        out.append({"key": k, "ko": ko, "ev": ev, "dep": dep, "p": [float(x.group(i)) / 100 for i in (5, 6, 7)]})
    return out


def tur(c):
    if time.time() - _son[0] < ARALIK:
        return 0
    _son[0] = time.time()
    db(c)
    now, n = int(time.time()), 0
    for x in oku():
        if c.execute("SELECT 1 FROM fp WHERE key=?", (x["key"],)).fetchone():
            if x["ko"] > now:
                c.execute("UPDATE fp SET sp1=?, spx=?, sp2=?, t2=? WHERE key=?", (*x["p"], now, x["key"]))
            continue
        c.execute("INSERT INTO fp VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)", (x["key"], x["ko"], x["ev"], x["dep"], *x["p"], *x["p"], now, now))
        n += 1
    import arb_ek
    for key, ev, dep, ko in c.execute("SELECT key, ev, dep, ko FROM fp WHERE fh IS NULL AND ko < ? AND ko > ?", (now - 9000, now - 72 * 3600)).fetchall():
        r = arb_ek.ng_skor(ev, dep, ko)
        if r and r[0] is not None:
            c.execute("UPDATE fp SET fh=?, fa=? WHERE key=?", (r[0], r[1], key))
    c.commit()
    if n:
        print(f"🧮 ForzaPitch +{n} maç", flush=True)
    return n


def karne():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    if not c.execute("SELECT name FROM sqlite_master WHERE name='fp'").fetchone():
        print("Henüz kayıt yok."); return
    R = c.execute("SELECT sp1, spx, sp2, fh, fa FROM fp WHERE fh IS NOT NULL").fetchall()
    n = c.execute("SELECT COUNT(*) FROM fp").fetchone()[0]
    c.close()
    print(f"\n=== ForzaPitch · {n} maç kayıtlı · {len(R)} sonuçlanmış · model ihtimali (maç öncesi son okuma) ===")
    if not R:
        return
    ms = lambda h, a: 0 if h > a else 2 if a > h else 1
    brier = sum(sum(((1 if ms(h, a) == j else 0) - (p1, px, p2)[j]) ** 2 for j in range(3)) for p1, px, p2, h, a in R) / len(R)
    print(f"  Brier skoru {brier:.3f} (düşük = iyi; rastgele 1/3 tahmin ≈ 0.667, iyi modeller ≈ 0.57–0.60)")
    for a_, b_ in ((0, .45), (.45, .55), (.55, .65), (.65, .75), (.75, 1.01)):
        X = [(max(range(3), key=lambda j: (p1, px, p2)[j]) == ms(h, a), max(p1, px, p2)) for p1, px, p2, h, a in R if a_ <= max(p1, px, p2) < b_]
        if X:
            print(f"  en yüksek ihtimal %{int(100 * a_)}–{int(100 * b_)}: n {len(X):>4} · tuttu %{round(100 * sum(k for k, _ in X) / len(X)):>3} "
                  f"· modelin beklediği %{round(100 * sum(p for _, p in X) / len(X)):>3}")


if __name__ == "__main__":
    karne()
