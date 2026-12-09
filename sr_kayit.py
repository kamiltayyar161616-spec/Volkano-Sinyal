"""09.12 kullanıcı: soccer-rating.com günlük tahmin sayfasını ARKA PLANDA kaydet ve tutuyor mu ölç (sadece kayıt, sinyal yok).
robots.txt: sadece /chart.pl yasak. Saatte bir tek istek (/today-prediction).
Satır: saat (Orta Avrupa), oran reytingi (− ev sahibinde değer, + deplasmanda), kupa, ev/deplasman, KALIN = sitenin değerli bulduğu
taraf, ⭐ = fazla değer verilmiş (kaçın), ↑/↓ oran yönü, 1/X/2 oranları. Sonuç NowGoal (arb_ek.ng_skor, sıkı eşleştirme).
Karne:  python3 sr_kayit.py"""
import html
import re
import sqlite3
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import arb_para as A

URL = "https://www.soccer-rating.com/today-prediction"
ARALIK = 3600
CET = timezone(timedelta(hours=1))
_son = [0]


def db(c):
    c.execute("""CREATE TABLE IF NOT EXISTS sr (key TEXT PRIMARY KEY, ko INTEGER, lig TEXT, ev TEXT, dep TEXT, puan INTEGER, kupa INTEGER,
                 kalin TEXT, yildiz TEXT, ok_ev TEXT, ok_dep TEXT, o1 REAL, ox REAL, o2 REAL, so1 REAL, sox REAL, so2 REAL, t1 INTEGER, t2 INTEGER,
                 fh INTEGER, fa INTEGER)""")


def _takim(h):
    a = re.search(r'<a href="[^"]+">([^<]+)</a>', h)
    return {"ad": html.unescape(a.group(1)).strip() if a else "", "kalin": "<b><a" in h,
            "yildiz": "star.gif" in h, "ok": "↓" if "&darr;" in h else "↑" if "&uarr;" in h else ""}


def oku():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as f:
        s = f.read().decode("utf-8", "replace")
    gun = datetime.now(CET).date()
    lig, out = "", []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", s, re.S):
        m = re.search(r'colspan="8".*?<b>([^<]+)</b>', tr, re.S)
        if m:
            lig = html.unescape(m.group(1)).strip(); continue
        td = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(td) < 7 or not re.match(r"\s*\d\d:\d\d", td[0]):
            continue
        p = re.match(r"\s*(-?\d+)", re.sub(r"<[^>]+>", " ", td[1]))
        iki = td[3].split("<br>", 1)
        if len(iki) != 2:
            continue
        e, d = _takim(iki[0]), _takim(iki[1])
        try:
            o = [float(re.sub(r"<[^>]+>", "", x).strip()) for x in td[4:7]]
        except ValueError:
            continue
        hh, mm = map(int, td[0].strip()[:5].split(":"))
        ko = datetime(gun.year, gun.month, gun.day, hh, mm, tzinfo=CET)
        out.append({"ko": int(ko.timestamp()), "lig": lig, "ev": e["ad"], "dep": d["ad"], "puan": int(p.group(1)) if p else None,
                    "kupa": int("cup.gif" in td[1]), "kalin": "1" if e["kalin"] else "2" if d["kalin"] else "",
                    "yildiz": "1" if e["yildiz"] else "2" if d["yildiz"] else "", "ok_ev": e["ok"], "ok_dep": d["ok"], "o": o})
    return out


def tur(c):
    if time.time() - _son[0] < ARALIK:
        return 0
    _son[0] = time.time()
    db(c)
    now, n = int(time.time()), 0
    for x in oku():
        key = f"{x['ev']}|{x['dep']}|{x['ko']}"
        if c.execute("SELECT 1 FROM sr WHERE key=?", (key,)).fetchone():
            if x["ko"] > now:   # maç başlamadan son oranı güncelle
                c.execute("UPDATE sr SET so1=?, sox=?, so2=?, t2=? WHERE key=?", (*x["o"], now, key))
            continue
        c.execute("INSERT INTO sr VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,NULL)",
                  (key, x["ko"], x["lig"], x["ev"], x["dep"], x["puan"], x["kupa"], x["kalin"], x["yildiz"], x["ok_ev"], x["ok_dep"],
                   *x["o"], *x["o"], now, now))
        n += 1
    import arb_ek
    for key, ev, dep, ko in c.execute("SELECT key, ev, dep, ko FROM sr WHERE fh IS NULL AND ko < ? AND ko > ?", (now - 9000, now - 72 * 3600)).fetchall():
        r = arb_ek.ng_skor(ev, dep, ko)
        if r and r[0] is not None:
            c.execute("UPDATE sr SET fh=?, fa=? WHERE key=?", (r[0], r[1], key))
    c.commit()
    if n:
        print(f"⭐ soccer-rating +{n} maç", flush=True)
    return n


def karne():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    if not c.execute("SELECT name FROM sqlite_master WHERE name='sr'").fetchone():
        print("Henüz kayıt yok."); return
    R = c.execute("SELECT puan, kalin, yildiz, so1, sox, so2, fh, fa, kupa FROM sr WHERE fh IS NOT NULL").fetchall()
    n_hep = c.execute("SELECT COUNT(*) FROM sr").fetchone()[0]
    c.close()
    print(f"\n=== soccer-rating · {n_hep} maç kayıtlı · {len(R)} sonuçlanmış · oran = sitenin gösterdiği son 1/X/2 ===")

    def ms(h, a):
        return "1" if h > a else "2" if a > h else "X"

    def satir(ad, X):
        """X: [(tuttu, oran)]"""
        X = [x for x in X if x[1]]
        if not X:
            print(f"  {ad:<46} —"); return
        w = sum(1 for k, _ in X if k)
        roi = sum((o - 1) if k else -1 for k, o in X) / len(X)
        bek = sum(1 / o for _, o in X) / len(X)
        print(f"  {'✅' if roi >= .35 else '🟡' if roi > 0 else '❌'} {ad:<44} n {len(X):>4} · tuttu %{round(100 * w / len(X)):>3} "
              f"· oranın ihtimali %{round(100 * bek):>3} · ROI {100 * roi:+6.1f}%")

    O = lambda r, s: {"1": r[3], "X": r[4], "2": r[5]}[s]
    satir("KALIN taraf kazanır (sitenin önerisi)", [(ms(r[6], r[7]) == r[1], O(r, r[1])) for r in R if r[1]])
    satir("⭐ yıldızlı taraf kazanır", [(ms(r[6], r[7]) == r[2], O(r, r[2])) for r in R if r[2]])
    satir("⭐ yıldızlının KARŞISI kazanır", [(ms(r[6], r[7]) == ("2" if r[2] == "1" else "1"), O(r, "2" if r[2] == "1" else "1")) for r in R if r[2]])
    for a, b in ((5, 15), (15, 30), (30, 999)):
        satir(f"oran reytingi |{a}–{b}| değerli taraf kazanır",
              [(ms(r[6], r[7]) == ("1" if r[0] < 0 else "2"), O(r, "1" if r[0] < 0 else "2")) for r in R if r[0] is not None and a <= abs(r[0]) < b])
    satir("kalın + reyting 5–99 aynı yön (site filtresi)", [(ms(r[6], r[7]) == r[1], O(r, r[1])) for r in R
                                                            if r[1] and r[0] is not None and 5 <= abs(r[0]) <= 99 and (r[0] < 0) == (r[1] == "1")])


if __name__ == "__main__":
    karne()
