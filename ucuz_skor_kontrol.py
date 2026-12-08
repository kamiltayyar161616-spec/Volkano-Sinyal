"""Ucuz A/Ü sonuç kontrolü.
  python3 ucuz_skor_kontrol.py [gün=14]          # SADECE OKUR: iddaa'nın resmi sonucuyla uyuşmayan kayıtları listeler
  python3 ucuz_skor_kontrol.py duzelt [gün=14]   # uyuşmayanları iddaa resmi sonucuna çevirir (iz, kupon, bkupon: skor + tuttu/yattı)
Kaynak: iddaa resmi sonuç kaydı (iddaa_skor, bitmiş maç). Resmi sonucu olmayan maçlara dokunulmaz.
'Maç içinde görülen skordan az' kayıtlar sadece sayılır: iddaa canlı skorunun yazıp geri aldığı (VAR iptali) goller — hata değil."""
import os
import sqlite3
import sys
import time

import iddaa_skor

A = [a for a in sys.argv[1:] if a != "duzelt"]
DUZELT = "duzelt" in sys.argv[1:]
GUN = int(A[0]) if A else 14
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ucuz_bot.db")
c = sqlite3.connect(DB if DUZELT else f"file:{DB}?mode=ro", uri=not DUZELT, timeout=30)
sinir = int(time.time()) - GUN * 86400

TABLO = {"iz": "SELECT key, iid, mac, g1, g2, h, a, NULL, NULL FROM iz WHERE t > ? AND h IS NOT NULL",
         "kupon": "SELECT key, iid, mac, g1, g2, h, a, bahis, cizgi FROM kupon WHERE t > ? AND h IS NOT NULL",
         "bkupon": "SELECT key, iid, mac, g1, g2, h, a, 'Üst', cizgi FROM bkupon WHERE t > ? AND h IS NOT NULL"}
R = []
for tb, q in TABLO.items():
    try:
        R += [(tb, *r) for r in c.execute(q, (sinir,)).fetchall()]
    except sqlite3.OperationalError:
        pass
RES = {}
yanlis, hayalet, mac_say = [], 0, set()
for tb, key, iid, mac, g1, g2, h, a, bahis, cz in R:
    mac_say.add(iid)
    if iid not in RES:
        try:
            RES[iid] = iddaa_skor.sonuc(iid)
        except Exception:
            RES[iid] = None
    r = RES[iid]
    if r and r[0] is not None and (h, a) != (r[0], r[1]):
        yanlis.append((tb, key, iid, mac, h, a, r[0], r[1], bahis, cz))
    elif h + a < (g1 or 0) + (g2 or 0):
        hayalet += 1

print(f"=== Ucuz A/Ü sonuç kontrolü · son {GUN} gün · {len(mac_say)} maç · {len(R)} kayıt ===")
for tb, key, iid, mac, h, a, rh, ra, bahis, cz in yanlis:
    print(f"❌ {tb:6} {str(mac)[:40]:40} kayıt {h}-{a} → iddaa resmi {rh}-{ra}" + (f" · {bahis} {cz or ''}" if bahis else ""))
    if DUZELT:
        if tb == "iz":
            c.execute("UPDATE iz SET h=?, a=? WHERE key=?", (rh, ra, key))
        else:
            w = (rh > ra) if bahis == "MS 1" else (ra > rh) if bahis == "MS 2" else (rh + ra > cz)
            c.execute(f"UPDATE {tb} SET h=?, a=?, kaz=? WHERE key=?", (rh, ra, int(w), key))
if DUZELT:
    c.commit()
print(f"\nözet: iddaa resmi sonuçla uyuşmayan {len(yanlis)} kayıt ({len({y[2] for y in yanlis})} maç)"
      + (" · DÜZELTİLDİ" if DUZELT else " · düzeltmek için: duzelt")
      + f" · iptal edilen gol (hata değil) {hayalet}")
c.close()
