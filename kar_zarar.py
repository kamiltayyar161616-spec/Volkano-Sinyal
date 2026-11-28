"""GERÇEK iddaa canlı bot kuponları — kâr/zarar (salt okunur). Kaynak: /root/iddaa-bot/m7_kupon.jsonl (durum=olustu: iddaa kabul etti).
Sonuç: iddaa_skor.sonuc(iid). Çalıştır: cd /root/Volkano-Sinyal && python3 kar_zarar.py"""
import json, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
sys.path.insert(0, "/root/Volkano-Sinyal")
import iddaa_skor

TR = timezone(timedelta(hours=3))
K, red, gor = [], 0, set()
for l in open("/root/iddaa-bot/m7_kupon.jsonl", errors="ignore"):
    try:
        x = json.loads(l)
    except ValueError:
        continue
    if x.get("durum") == "red":
        red += 1
    if x.get("durum") != "olustu" or x.get("key") in gor:
        continue
    gor.add(x.get("key")); K.append(x)
K.sort(key=lambda x: x["t"])


def sonuc(x):
    try:
        r = iddaa_skor.sonuc(x["iid"])
    except Exception:
        return None
    if not r or r[0] is None:
        return None
    h, a = r[0], r[1]
    b = x["key"].split("|")[-1]
    if b.startswith("MS"):
        return h > a if b == "MS 1" else h == a if b == "MS X" else a > h
    c = float(x["cizgi"])
    return (h + a > c) if "st" in b.lower() else (h + a < c)


G = defaultdict(lambda: [0, 0, 0, 0.0, 0.0])          # n, tutan, bekleyen, yatan, dönen
toplam = [0, 0, 0, 0.0, 0.0]
satir = []
for x in K:
    tut = float(x.get("tutar") or 50); o = float(x.get("kupon_oran") or x.get("oran"))
    w = sonuc(x)
    gun = datetime.fromtimestamp(x["t"], TR).strftime("%d.%m")
    kural = x.get("kural") or "ana"
    ob = "<1.70" if o < 1.7 else "1.70-2.00" if o < 2.0 else "2.00-2.50" if o < 2.5 else "2.50+"
    for k in (("gün", gun), ("kural", kural), ("oran", ob), ("TOPLAM", "")):
        z = G[k] if k[0] != "TOPLAM" else toplam
        z[0] += 1
        if w is None:
            z[2] += 1
        else:
            z[3] += tut; z[1] += w; z[4] += tut * o if w else 0
    satir.append((x["t"], x.get("mac", "")[:30], x.get("dk"), x.get("skor"), x["key"].split("|")[-1], o, tut, w, kural))
fm = lambda z: f"kupon {z[0]:3d} · tutan {z[1]:3d} / biten {z[0] - z[2]:3d} · bekleyen {z[2]:2d} · yatan {z[3]:7.0f} TL · dönen {z[4]:7.0f} TL · NET {z[4] - z[3]:+7.0f} TL" + (f" · ROI {100 * (z[4] - z[3]) / z[3]:+.1f}%" if z[3] else "")
print(f"GERÇEK KUPONLAR (iddaa kabul etti) · reddedilen {red}")
print("  TOPLAM   " + fm(toplam))
for ana in ("gün", "kural", "oran"):
    print(f"-- {ana}")
    for k in sorted(k for k in G if k[0] == ana):
        print(f"  {k[1]:10s} " + fm(G[k]))
print("-- son 15 kupon")
for t, mac, dk, sk, b, o, tut, w, ku in satir[-15:]:
    print(f"  {datetime.fromtimestamp(t, TR):%d.%m %H:%M} {mac:30s} {float(dk or 0):.0f}' {sk} {b:8s} {o:.2f} {tut:.0f}TL {ku:4s} {'✓' if w else '✗' if w is False else 'bekliyor'}")
