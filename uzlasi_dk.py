"""Uzlaşı: sinyaller hangi dakikada geliyor, hangi dakikada gelenler kazanıyor — SADECE OKUR.
Kısma %12+ (kârlı grup) ve hepsi için dakika bandına göre: sinyal sayısı, tuttu, beklenen (1/1xBet oranı), ROI; ayrıca MS seçeneği ve skor durumuna göre.
Kullanım: python3 uzlasi_dk.py"""
import os
import re
import sqlite3
from collections import defaultdict

import xb_sapma as X

c = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'xb_sapma.db')}?mode=ro", uri=True)
R = c.execute("SELECT pazar, sec, xb, sap, h, a, g1, g2, dk, detay FROM s WHERE h IS NOT NULL").fetchall()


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


# 09.12 kullanıcı: "0-0'da MS 2 sinyali geliyor — maçta gol oluyor mu, yoksa 0-0 mı bitiyor? gol habercisi mi?"
import json
import math


def lam_of(r):
    """kalan gol beklentisi: sinyal anında kaydedilmiş piyasa λ'sı (09.12'den sonra), yoksa ortalama maç (2.6 gol/90 dk)"""
    try:
        l = (json.loads(r[9] or "{}") or {}).get("lam")
        if l:
            return float(l), True
    except (ValueError, TypeError, AttributeError):
        pass
    return 2.6 * max(0, 92 - (dakika(r[8]) or 0)) / 90, False


def gol_tablo(ad, L, f):
    D = defaultdict(list)
    for r in L:
        k = f(r)
        if k is not None:
            D[k].append(r)
    print(f"\n{ad}")
    print(f"  {'':30} {'n':>4} {'gol geldi':>9} {'(beklenen)':>10} {'2+ gol':>7} {'(beklenen)':>10} {'seçilen attı':>12} {'rakip attı':>10} {'aynı bitti':>10}")
    for k in sorted(D, key=str):
        V = D[k]; n = len(V)
        gel = sum(1 for r in V if r[4] + r[5] > r[6] + r[7])
        iki = sum(1 for r in V if r[4] + r[5] >= r[6] + r[7] + 2)
        sec_at = [r for r in V if r[1] in ("1", "2")]
        at = sum(1 for r in sec_at if ((r[4] > r[6]) if r[1] == "1" else (r[5] > r[7])))
        rk = sum(1 for r in sec_at if ((r[5] > r[7]) if r[1] == "1" else (r[4] > r[6])))
        LL = [lam_of(r)[0] for r in V]
        b1 = sum(1 - math.exp(-l) for l in LL) / n
        b2 = sum(1 - math.exp(-l) * (1 + l) for l in LL) / n
        print(f"  {str(k):30} {n:4d} {100 * gel / n:8.0f}% {100 * b1:9.0f}% {100 * iki / n:6.0f}% {100 * b2:9.0f}% "
              f"{(f'{100 * at / len(sec_at):11.0f}%' if sec_at else '           -'):>12} {(f'{100 * rk / len(sec_at):9.0f}%' if sec_at else '        -'):>10} "
              f"{100 * (n - gel) / n:9.0f}%")


MS = [r for r in L if r[0] == "MS"]
gol_tablo("MS SİNYALİ SONRASI GOL · seçenek × skor (hepsi)", MS,
          lambda r: f"MS {r[1]} · {'0-0' if r[6] + r[7] == 0 else 'berabere' if r[6] == r[7] else 'gollü fark'}")
gol_tablo("MS SİNYALİ SONRASI GOL · seçenek × dakika (sadece 0-0'da gelenler)", [r for r in MS if r[6] + r[7] == 0],
          lambda r: f"MS {r[1]} · {bant(dakika(r[8]))}")
gol_tablo("MS SİNYALİ SONRASI GOL · Kısma %12+ ve 0-0", [r for r in MS if r[6] + r[7] == 0 and r[3] <= -0.12],
          lambda r: f"MS {r[1]}")
print("\n(beklenen) = sinyal anında piyasanın beklediği kalan gol (λ) ile; 09.12 öncesi sinyallerde λ kaydı yok -> ortalama maç (90 dk'da 2.6 gol) varsayımı."
      f" λ kaydı olan MS sinyali: {sum(1 for r in MS if lam_of(r)[1])}")
