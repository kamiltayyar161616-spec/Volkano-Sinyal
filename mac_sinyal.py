"""Bir maçın bugünkü bütün iddaa sinyalleri — SADECE OKUR.
  python3 mac_sinyal.py Bayern Galatasaray [saat=8]
Her maç için zaman sırasıyla: goller (canlı skor), Ucuz A/Ü sinyalleri (aynı dakikadakiler birlikte, kaçlı), İddaa Sinyal kayıtları,
ve test_tum'daki bütün pazarlarda ucuz (değer ≤ 0.60) seçenekler."""
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
TR = timezone(timedelta(hours=3))
ADLAR = [a for a in sys.argv[1:] if not a.isdigit()] or ["Bayern"]
SAAT = int(next((a for a in sys.argv[1:] if a.isdigit()), 8))
sinir = int(time.time()) - SAAT * 3600
ST = {"14": "MS A/Ü", "203": "Ev gol A/Ü", "207": "Dep gol A/Ü", "4": "MS", "131": "KG", "136": "Tek/Çift"}


def ro(p):
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=30)


def sa(t):
    return datetime.fromtimestamp(t, TR).strftime("%H:%M:%S")


u = ro(os.path.join(KOK, "data", "ucuz_bot.db"))
for ad in ADLAR:
    M = u.execute("SELECT DISTINCT iid, mac FROM iz WHERE t > ? AND mac LIKE ?", (sinir, f"%{ad}%")).fetchall()
    if not M:
        print(f"\n### '{ad}': son {SAAT} saatte Ucuz A/Ü kaydı yok"); continue
    for iid, mac in M:
        print(f"\n{'=' * 70}\n### {mac} (iddaa {iid})")
        sk = u.execute("SELECT t, g1, g2 FROM skor WHERE iid=? ORDER BY t", (iid,)).fetchall()
        print("GOLLER (canlı skor):", " → ".join(f"{sa(t)} {a}-{b}" for t, a, b in sk) or "kayıt yok")
        print("\nUCUZ A/Ü SİNYALLERİ (aynı dakika = aynı anda):")
        D = defaultdict(list)
        for t, dk, g1, g2, sin, cz, o, adil, r, gs in u.execute(
                "SELECT t, dk, g1, g2, sinyal, cz, oran, adil, r, gol_sn FROM iz WHERE iid=? ORDER BY t", (iid,)):
            D[(t // 60, g1, g2)].append((t, dk, sin, o, adil, r, gs))
        for (m, g1, g2), L in sorted(D.items()):
            us = sum(1 for x in L if x[2].startswith("Üst"))
            print(f"  {sa(L[0][0])} {L[0][1]:.0f}' {g1}-{g2} · {len(L)}'lü ({us} Üst) · "
                  + ", ".join(f"{x[2]} @{x[3]} adil {x[4]} değer {x[5]:.2f}" for x in L)
                  + (f" · gol +{L[0][6]} sn" if L[0][6] and L[0][6] > 0 else " · gol yok" if L[0][6] == -1 else ""))
        try:
            s = ro(os.path.join(KOK, "data", "iddaa_sinyal.db"))
            R = s.execute("SELECT t, dk, g1, g2, yon, n, tip, sec, gol_sn, gol_yon, kaz FROM s WHERE iid=? ORDER BY t", (iid,)).fetchall()
            s.close()
            print("\nİDDAA SİNYAL:", "yok" if not R else "")
            for t, dk, g1, g2, yon, n, tip, sec, gs, gy, kaz in R:
                print(f"  {sa(t)} {dk:.0f}' {g1}-{g2} · {'GÜÇLÜ' if tip == 'ana' else 'ZAYIF'} · {yon} gol · güç {n} · {', '.join(json.loads(sec or '[]'))}"
                      + (f" · gol {gs // 60} dk sonra ({gy})" if gs else "") + (f" · {'tuttu' if kaz else 'yattı'}" if kaz is not None else ""))
        except Exception as ex:
            print("\nİDDAA SİNYAL: okunamadı", ex)
        print("\nBÜTÜN PAZARLAR · iddaa'nın Pinnacle'a göre ucuz verdiği (değer ≤ 0.60), dakika dakika:")
        T = defaultdict(dict)
        try:
            for l in open("/root/iddaa-bot/test_tum.jsonl", encoding="utf-8", errors="ignore"):
                if str(iid) not in l:
                    continue
                x = json.loads(l)
                if int(x.get("iid") or 0) != iid or int(x["t"]) < sinir or not x.get("odd") or not x.get("p"):
                    continue
                r = float(x["odd"]) * float(x["p"])
                if r > 0.60:
                    continue
                k = (ST.get(str(x["st"]), str(x["st"])), str(x["n"]), x.get("sov"))
                T[(int(x["t"]) // 60, int(x["g1"]), int(x["g2"]))].setdefault(k, (int(x["t"]), float(x["dk"]), float(x["odd"]), round(r, 2)))
        except FileNotFoundError:
            print("  test_tum yok")
        for (m, g1, g2), K in sorted(T.items()):
            v = sorted(K.items(), key=lambda z: z[1][3])
            print(f"  {sa(v[0][1][0])} {v[0][1][1]:.0f}' {g1}-{g2} · {len(v)} seçenek: "
                  + ", ".join(f"{a} {n}{'' if s in (None, 'None', '') else ' ' + str(s)} @{o} ({r})" for (a, n, s), (_, _, o, r) in v))
u.close()
