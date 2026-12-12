"""NOWW analiz (SALT OKUNUR, hiçbir şeyi değiştirmez): seçim beraberlik (X) çıkınca alternatif kurallar ne yapardı?
  python3 noww_analiz.py"""
import json
import os
import sqlite3

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "noww.db")
T = 50.0


def yukle():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    R = []
    for r in c.execute("SELECT fark, ms, pick, h, a FROM k WHERE durum IN ('kazandi','kaybetti') ORDER BY bas"):
        try:
            f, m = json.loads(r["fark"]), json.loads(r["ms"])
        except (TypeError, ValueError):
            continue
        if len(f) != 3 or len(m) != 3 or r["h"] is None or r["a"] is None:
            continue
        R.append((f, m, r["pick"], 0 if r["h"] > r["a"] else (1 if r["h"] == r["a"] else 2)))
    return R


KURAL = (
    ("Şimdiki (X dahil)", lambda f, m, p: p),
    ("X→küçük fark 1/2", lambda f, m, p: p if p != 1 else (0 if f[0] <= f[2] else 2)),
    ("X→düşük oran 1/2", lambda f, m, p: p if p != 1 else (0 if m[0] <= m[2] else 2)),
    ("X çıkarsa oynama", lambda f, m, p: None if p == 1 else p),
)


def say(R, k):
    n = w = 0
    net = 0.0
    for f, m, p, res in R:
        s = k(f, m, p)
        if s is None:
            continue
        n += 1
        if s == res:
            w += 1
            net += T * (m[s] - 1)
        else:
            net -= T
    return n, w, net


def yaz(R, baslik):
    print(f"--- {baslik} ---")
    print(f"{'kural':<18}{'n':>4}{'isabet':>8}{'net':>7}{'ROI':>6}")
    for ad, k in KURAL:
        n, w, net = say(R, k)
        pct = 100.0 * w / n if n else 0.0
        roi = 100.0 * net / (T * n) if n else 0.0
        print(f"{ad:<18}{n:>4}{pct:>7.0f}%{net:>+7.0f}{roi:>+5.0f}%")


def main():
    R = yukle()
    X = [r for r in R if r[2] == 1]
    print(f"Biten kupon: {len(R)} · X seçilen: {len(X)}")
    if not R:
        return
    yaz(R, "Tüm kuponlar (50 ₺)")
    if X:
        yaz(X, "Sadece X seçilenler")
        d = [sum(1 for r in X if r[3] == i) for i in range(3)]
        print(f"X seçilenlerde gerçek sonuç: 1 %{100*d[0]/len(X):.0f} · X %{100*d[1]/len(X):.0f} · 2 %{100*d[2]/len(X):.0f}")
    Y = [r for r in R if r[2] != 1]
    if Y:
        print(f"X dışı seçimler: {len(Y)} kupon, isabet %{100.0*sum(1 for r in Y if r[2]==r[3])/len(Y):.0f}")


if __name__ == "__main__":
    main()
