"""Erken uyarı listesi — SADECE OKUR: hangi maçta uyarı geldi, sonra sinyal/gol geldi mi"""
import sqlite3, time
from datetime import datetime, timedelta, timezone
TR = timezone(timedelta(hours=3))
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/ucuz_bot.db?mode=ro", uri=True)
ad = {i: m for i, m in c.execute("SELECT iid, MAX(mac) FROM iz GROUP BY iid")}
son = {i: g for i, g in c.execute("SELECT iid, MAX(g1+g2) FROM skor GROUP BY iid")}
R = c.execute("SELECT iid, t, dk, g1, g2, L, oran, deger, vk, sinyal_t, gol_t, cozuldu, n_sin, n_yak FROM erken WHERE tip='yak' ORDER BY t").fetchall()
print("[YAMA-ERKEN2: güç 3+ yaklaşma · sinyal = güç 3+ geldi]")
print(f"uyarı {len(R)} · çözülen {sum(r[11] for r in R)} · maç {len({r[0] for r in R})}\n")
print(f"{'saat':<6}{'maç':<34}{'dk':>4} {'skor':<5}{'çizgi':<9}{'iddaa':>6}{'değer':>6}{'VK':>6}  {'güç3':<12}{'gol':<12}{'son'}")
for iid, t, dk, g1, g2, L, o, d, vk, st, gt, cz, ns, ny in R:
    sin = "-" if not cz else (f"✓ {st - t:+d}sn" if st else "yok")
    gol = "-" if not cz and not gt else (f"✓ {gt - t:+d}sn" if gt else "yok")
    print(f"{datetime.fromtimestamp(t, TR):%H:%M} {(ad.get(iid) or str(iid))[:33]:<34}{(dk or 0):>4.0f} {g1}-{g2:<3}Üst {L:<5}{o or 0:>6.2f}{(d or 0):>6.2f}{(vk or 0):>6.2f}  {sin:<12}{gol:<12}{son.get(iid, '?')}  (güç {ns}/yakın {ny})")
