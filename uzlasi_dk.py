"""Uzlaşı: sinyaller hangi dakikada geliyor, hangi dakikada gelenler kazanıyor — SADECE OKUR.
Kısma %12+ (kârlı grup) ve hepsi için dakika bandına göre: sinyal sayısı, tuttu, beklenen (1/1xBet oranı), ROI; ayrıca MS seçeneği ve skor durumuna göre.
Kullanım: python3 uzlasi_dk.py"""
import os
import re
import sqlite3
from collections import defaultdict

import xb_sapma as X

c = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'xb_sapma.db')}?mode=ro", uri=True)
R = c.execute("SELECT pazar, sec, xb, sap, h, a, g1, g2, dk FROM s WHERE h IS NOT NULL").fetchall()


def dakika(dk):
    m = re.match(r"\s*(\d+)", str(dk or ""))
    if not m:
        return 46 if "HT" in str(dk).upper() or "DEVRE" in str(dk).upper() else None
    return int(m.group(1))


def bant(d):
    for a, b, ad in ((0, 16, "0-15'"), (16, 31, "16-30'"), (31, 46, "31-45'"), (46, 61, "46-60'"), (61, 76, "61-75'"), (76, 200, "76-90'")):
        if a <= d < b:
            return ad


def tablo(ad, L, f):
    D = defaultdict(list)
    for r in L:
        k = f(r)
        if k is not None:
            D[k].append(r)
    print(f"\n{ad}")
    print(f"  {'':26} {'n':>4} {'tuttu':>6} {'beklenen':>8} {'ROI':>6} {'ort oran':>8}")
    for k in sorted(D, key=str):
        V = D[k]; n = len(V)
        w = sum(1 for r in V if X.kazandi(r[0], r[1], r[4], r[5]))
        net = sum((r[2] - 1) if X.kazandi(r[0], r[1], r[4], r[5]) else -1 for r in V)
        print(f"  {str(k):26} {n:4d} {100 * w / n:5.0f}% {100 * sum(1 / r[2] for r in V) / n:7.0f}% {100 * net / n:+5.0f}% {sum(r[2] for r in V) / n:8.2f}")


L = [r for r in R if dakika(r[8]) is not None]
K = [r for r in L if r[3] <= -0.12]
print(f"=== UZLAŞI · biten {len(R)} sinyal (dakikası okunan {len(L)}) · Kısma %12+ : {len(K)} ===")
tablo("KISMA %12+ · DAKİKAYA GÖRE", K, lambda r: bant(dakika(r[8])))
tablo("KISMA %12+ · DAKİKA × PAZAR", K, lambda r: f"{bant(dakika(r[8]))} · {'MS ' + r[1] if r[0] == 'MS' else 'A/Ü'}")
tablo("KISMA %12+ · DAKİKA × SKOR", K, lambda r: f"{bant(dakika(r[8]))} · {'berabere' if r[6] == r[7] else 'fark 1' if abs(r[6] - r[7]) == 1 else 'fark 2+'}")
tablo("HEPSİ · DAKİKAYA GÖRE (karşılaştırma)", L, lambda r: bant(dakika(r[8])))
