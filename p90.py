"""09.12 kullanıcı: Pattern90 (pattern90.com/widget/data.json, ücretsiz, 2 dk'da bir güncellenir) uyarılarını ARKA PLANDA kaydet.
robots.txt: Allow / (yasak sadece /admin /account /login /join). 5 dk'da bir tek istek.
Kaydedilen: mw (para uyarıları: STEAMER / DRIFTER / VOLUME SURGE), drops (oran düşüşleri), vb (değerli bahis).
Sonuç NowGoal'dan (arb_ek.ng_skor, sıkı eşleştirme). Sayfa yok — karne:  python3 p90.py"""
import json
import re
import sqlite3
import time
import urllib.request
from datetime import datetime, timezone

import arb_para as A

URL = "https://pattern90.com/widget/data.json?page=1"
ARALIK = 300
_son = [0]


def db(c):
    c.execute("""CREATE TABLE IF NOT EXISTS p90 (key TEXT PRIMARY KEY, tur TEXT, t INTEGER, ko INTEGER, mac TEXT, lig TEXT, kind TEXT,
                 side TEXT, mkt TEXT, o1 REAL, o2 REAL, pct REAL, vol REAL, volpct REAL, strong INTEGER, ham TEXT,
                 fh INTEGER, fa INTEGER, sonuc INTEGER)""")


def tur(c):
    if time.time() - _son[0] < ARALIK:
        return 0
    _son[0] = time.time()
    db(c)
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as f:
        d = json.loads(f.read().decode("utf-8", "replace"))
    now, n = int(time.time()), 0
    for tr in ("mw", "drops", "vb"):
        for x in d.get(tr) or []:
            mac, ko = x.get("match") or "", int(x.get("ko") or 0)
            kind = (x.get("kind") or "?") if tr == "mw" else {"drops": "DROP", "vb": "VALUE"}[tr]
            side = x.get("side") or ""
            key = f"{tr}|{kind}|{mac}|{side}|{ko}"
            o1 = x.get("from") if tr != "vb" else x.get("fair")
            o2 = x.get("to") if tr != "vb" else x.get("odd")
            cur = c.execute("INSERT OR IGNORE INTO p90 (key, tur, t, ko, mac, lig, kind, side, mkt, o1, o2, pct, vol, volpct, strong, ham) "
                            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (key, tr, now, ko, mac, x.get("lg") or "", kind, side, x.get("mkt") or "", o1, o2,
                             x.get("pct") if tr != "vb" else x.get("edge"), x.get("vol"), x.get("volPct"),
                             int(bool(x.get("strong"))), json.dumps(x, ensure_ascii=False)))
            n += cur.rowcount
    # sonuç
    import arb_ek
    for key, mac, ko in c.execute("SELECT key, mac, ko FROM p90 WHERE fh IS NULL AND ko < ? AND ko > ?", (now - 9000, now - 72 * 3600)).fetchall():
        if "–" not in mac:
            continue
        ev, dep = [s.strip() for s in mac.split("–", 1)]
        r = arb_ek.ng_skor(ev, dep, ko)
        if r and r[0] is not None:
            c.execute("UPDATE p90 SET fh=?, fa=? WHERE key=?", (r[0], r[1], key))
    c.commit()
    if n:
        print(f"📡 Pattern90 +{n} uyarı", flush=True)
    return n


def tuttu(side, h, a):
    """HOME/DRAW/AWAY, OVER x / UNDER x — seçenek gerçekleşti mi; bilinmiyorsa None"""
    s = (side or "").upper().strip()
    if s in ("HOME", "1"):
        return h > a
    if s in ("AWAY", "2"):
        return a > h
    if s in ("DRAW", "X"):
        return h == a
    m = re.match(r"(OVER|UNDER)\s*([\d.]+)", s)
    if m:
        L = float(m.group(2))
        return (h + a > L) if m.group(1) == "OVER" else (h + a < L)
    return None


def karne():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    db_ok = c.execute("SELECT name FROM sqlite_master WHERE name='p90'").fetchone()
    if not db_ok:
        print("Henüz kayıt yok."); return
    R = c.execute("SELECT tur, kind, side, o1, o2, vol, strong, fh, fa, mac, ko FROM p90").fetchall()
    c.close()
    print(f"\n=== Pattern90 · {len(R)} uyarı · sonuçlanan {sum(1 for r in R if r[7] is not None)} ===")
    G = {}
    for tr, kind, side, o1, o2, vol, strong, fh, fa, mac, ko in R:
        if fh is None:
            continue
        k = tuttu(side, fh, fa)
        if k is None:
            continue
        oran = o2 or o1
        for g in (f"{tr} · {kind}", f"{tr} · {kind} · {'güçlü' if strong else 'normal'}" if tr == "mw" else None):
            if g:
                G.setdefault(g, []).append((k, oran))
    for g, X in sorted(G.items()):
        w = sum(1 for k, _ in X if k)
        bek = sum(1 / o for _, o in X if o) / max(1, sum(1 for _, o in X if o))
        roi = sum((o - 1) if k else -1 for k, o in X if o) / max(1, sum(1 for _, o in X if o))
        print(f"  {g:<30} n {len(X):>4} · tuttu %{round(100 * w / len(X)):>3} · oranın ihtimali %{round(100 * bek):>3} · ROI {100 * roi:+.1f}%")
    print("STEAMER/DRIFTER: uyarıdaki tarafın gerçekleşmesi sayılır (DRIFTER için düşük beklenir) · VOLUME SURGE tarafsız, sayılmaz")


if __name__ == "__main__":
    karne()
