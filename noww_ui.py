"""SAHA - NOWW sekmesi arayüzü: noww.db'yi SADECE okur (kayıt yapan noww.py servisi değişmez).
templates/noww.html bu fonksiyonun döndürdüğü sözlükle çizilir."""
import json
import os
import sqlite3
from collections import Counter
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(KOK, "data", "noww.db")
TR = timezone(timedelta(hours=3))
KASA0 = 5000.0
GUNLER = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
MAVI, MOR, TURUNCU, ELA = "#4da3ff", "#a66bff", "#ff8c1a", "#c9a26b"


def _db():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
    c.row_factory = sqlite3.Row
    return c


def _js(x):
    try:
        v = json.loads(x) if x else None
        if isinstance(v, list) and len(v) == 3:
            return [float(i) for i in v]
    except (ValueError, TypeError):
        pass
    return [0.0, 0.0, 0.0]


def _ist(X):
    n = len(X)
    w = sum(1 for r in X if r["durum"] == "kazandi")
    net = sum(r["net"] or 0 for r in X)
    st = sum(r["tutar"] or 0 for r in X)
    return n, w, (100.0 * w / n if n else 0.0), net, (100.0 * net / st if st else 0.0)


def _bar(ad, alt, X, renk):
    n, w, pct, net, roi = _ist(X)
    txt = f"%{pct:.0f} · {w}/{n} · {net:+.0f} ₺" if n else "veri yok"
    return {"ad": ad, "alt": alt, "pct": round(pct, 1), "txt": txt, "renk": renk}


def _sp(r):
    f = sorted(_js(r["fark"]))
    return f[1] - f[0]


def _kart(r):
    res = None
    if r["h"] is not None and r["a"] is not None:
        res = 0 if r["h"] > r["a"] else (1 if r["h"] == r["a"] else 2)
    cls = {"acik": "acik", "kazandi": "kazandi", "kaybetti": "kaybetti"}.get(r["durum"], "iade")
    return {"saat": datetime.fromtimestamp(r["bas"], TR).strftime("%d.%m %H:%M"), "mac": r["mac"], "lig": r["lig"] or "",
            "cls": cls, "pick": r["pick"] or 0, "res": res, "fark": _js(r["fark"]), "ms": _js(r["ms"]),
            "oran": r["oran"] or 0.0, "tutar": r["tutar"] or 0.0,
            "skor": f"{r['h']}-{r['a']}" if r["h"] is not None else "", "net": r["net"] or 0.0,
            "buro": r["n_buro"] or 0, "ortak": bool(r["ortak"])}


def _kasa_svg(P):
    if len(P) < 2:
        return '<div class="nw-bos">Henüz biten kupon yok. İlk sonuçlar geldikçe kasa eğrisi burada çizilir.</div>'
    W, H, L, R, T, B = 640, 190, 46, 14, 14, 22
    lo, hi = min(P + [KASA0]), max(P + [KASA0])
    pad = max((hi - lo) * 0.08, 5.0)
    lo, hi = lo - pad, hi + pad
    X = lambda i: L + (W - L - R) * i / (len(P) - 1)
    Y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))
    pts = [(X(i), Y(v)) for i, v in enumerate(P)]
    yol = " ".join(("M" if i == 0 else "L") + f"{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pts))
    alan = yol + f" L{pts[-1][0]:.1f},{H - B} L{pts[0][0]:.1f},{H - B} Z"
    y0 = Y(KASA0)
    s = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Kasa eğrisi" style="display:block">',
         f'<defs><linearGradient id="nwA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff8c1a" stop-opacity=".38"/>'
         f'<stop offset="1" stop-color="#a66bff" stop-opacity="0"/></linearGradient>'
         f'<linearGradient id="nwS" gradientUnits="userSpaceOnUse" x1="{L}" y1="0" x2="{W - R}" y2="0">'
         f'<stop offset="0" stop-color="#a66bff"/><stop offset=".55" stop-color="#4da3ff"/><stop offset="1" stop-color="#ff8c1a"/></linearGradient></defs>',
         f'<line x1="{L}" x2="{W - R}" y1="{y0:.1f}" y2="{y0:.1f}" stroke="{ELA}" stroke-dasharray="4 4" opacity=".7"/>',
         f'<text x="4" y="{y0 + 3:.1f}" fill="{ELA}" font-size="10">{KASA0:.0f}</text>',
         f'<text x="4" y="{T + 8}" fill="#8c9ab2" font-size="10">{hi:.0f}</text>',
         f'<text x="4" y="{H - B - 2}" fill="#8c9ab2" font-size="10">{lo:.0f}</text>',
         f'<path d="{alan}" fill="url(#nwA)"/>',
         f'<path d="{yol}" fill="none" stroke="url(#nwS)" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>']
    if len(P) <= 61:
        for i in range(1, len(P)):
            x, y = pts[i]
            renk = "#6fd89a" if P[i] >= P[i - 1] else "#e0685a"
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{renk}" stroke="#080d18" stroke-width="1"/>')
    x, y = pts[-1]
    s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{TURUNCU}" stroke="#fff" stroke-width="1.5"/>')
    s.append(f'<text x="{x - 8:.1f}" y="{max(y - 9, T + 10):.1f}" text-anchor="end" fill="{TURUNCU}" font-size="12" font-weight="700">{P[-1]:.0f} ₺</text>')
    s.append("</svg>")
    return "".join(s)


def veri(g=None):
    g = "bitti" if g == "bitti" else "acik"
    d = {"g": g, "hata": None}
    try:
        c = _db()
        rows = [dict(r) for r in c.execute("SELECT * FROM k ORDER BY bas DESC")]
        c.close()
    except Exception as ex:
        d["hata"] = f"noww.db okunamadı: {type(ex).__name__} {str(ex)[:120]}"
        return d
    bit = [r for r in rows if r["durum"] in ("kazandi", "kaybetti")]
    iade = [r for r in rows if r["durum"] == "sonucsuz"]
    acik = [r for r in rows if r["durum"] == "acik"]
    atl = [r for r in rows if r["durum"] == "atlandi"]
    n, w, pct, net, roi = _ist(bit)
    d["kpi"] = {"kasa": KASA0 + net, "net": net, "roi": roi, "pct": pct, "w": w, "n": n,
                "acik_n": len(acik), "acik_tutar": sum(r["tutar"] or 0 for r in acik)}
    d["sayi"] = {"acik": len(acik), "bitti": len(bit) + len(iade)}
    P = [KASA0]
    for r in sorted(bit, key=lambda r: (r["sonuc_t"] or r["bas"])):
        P.append(P[-1] + (r["net"] or 0))
    d["kasa_svg"] = _kasa_svg(P)
    d["acik"] = [_kart(r) for r in acik]
    gun = {}
    for r in sorted(bit + iade, key=lambda r: r["bas"], reverse=True)[:400]:
        t = datetime.fromtimestamp(r["bas"], TR)
        k = f"{GUNLER[t.weekday()]} {t:%d.%m}"
        G = gun.setdefault(k, {"gun": k, "net": 0.0, "n": 0, "kartlar": []})
        G["net"] += r["net"] or 0
        G["n"] += 1
        G["kartlar"].append(_kart(r))
    d["gunler"] = list(gun.values())
    d["sec"] = [_bar("1", "ev sahibi", [r for r in bit if r["pick"] == 0], MAVI),
                _bar("X", "beraberlik", [r for r in bit if r["pick"] == 1], MOR),
                _bar("2", "deplasman", [r for r in bit if r["pick"] == 2], TURUNCU)]
    B = ((0, 2, "Çok yakın", "< 2 puan", ELA), (2, 5, "Yakın", "2–5 puan", MAVI),
         (5, 10, "Orta", "5–10 puan", MOR), (10, 1e9, "Açık", "10+ puan", TURUNCU))
    d["aclik"] = [_bar(a, b, [r for r in bit if lo <= _sp(r) < hi], c) for lo, hi, a, b, c in B]
    d["ortak"] = [_bar("Aynı", "favori = seçim", [r for r in bit if r["ortak"]], MAVI),
                  _bar("Farklı", "favori ≠ seçim", [r for r in bit if not r["ortak"]], MOR)]
    d["atl"] = Counter(r["neden"] or "?" for r in atl).most_common()
    return d
