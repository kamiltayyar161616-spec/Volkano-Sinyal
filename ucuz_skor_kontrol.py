"""Ucuz A/Ü sonuç kontrolü — SADECE OKUR (veritabanı salt-okuma açılır, hiçbir şey yazmaz).
Kayıtlı maç sonu skoru (iz / kupon tablosu) şu kontrollerle karşılaştırılır:
  1) iddaa'nın resmi sonuç kaydı (iddaa_skor, bitmiş maç) şimdi farklı mı?
  2) imkânsız skor: kayıtlı sonuç, maç içinde görülen skordan (sinyal anı + canlı skor tablosu) daha az gollü mü?
Kullanım: python3 ucuz_skor_kontrol.py [gün=14]"""
import os
import sqlite3
import sys
import time

import iddaa_skor

GUN = int(sys.argv[1]) if len(sys.argv) > 1 else 14
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ucuz_bot.db")
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30)
sinir = int(time.time()) - GUN * 86400

M = {}                                   # iid -> {mac, kayıtlı skorlar, en yüksek canlı ev/dep golü}
for tablo in ("iz", "kupon"):
    try:
        R = c.execute(f"SELECT iid, mac, g1, g2, h, a FROM {tablo} WHERE t > ? AND h IS NOT NULL", (sinir,)).fetchall()
    except sqlite3.OperationalError:
        continue
    for iid, mac, g1, g2, h, a in R:
        x = M.setdefault(iid, {"mac": mac, "kay": set(), "tablo": set(), "m1": 0, "m2": 0})
        x["kay"].add((h, a)); x["tablo"].add(tablo)
        x["m1"] = max(x["m1"], g1 or 0); x["m2"] = max(x["m2"], g2 or 0)
for iid, x in M.items():
    r = c.execute("SELECT MAX(g1), MAX(g2) FROM skor WHERE iid=?", (iid,)).fetchone()
    if r and r[0] is not None:
        x["m1"] = max(x["m1"], r[0]); x["m2"] = max(x["m2"], r[1])
c.close()

n_idd = n_imk = n_cok = 0
print(f"=== Ucuz A/Ü sonuç kontrolü · son {GUN} gün · sonuçlanmış maç {len(M)} ===")
for iid, x in sorted(M.items()):
    sor = []
    if len(x["kay"]) > 1:
        n_cok += 1; sor.append(f"aynı maça farklı skorlar kayıtlı {sorted(x['kay'])}")
    try:
        r = iddaa_skor.sonuc(iid)
    except Exception:
        r = None
    for h, a in x["kay"]:
        if r and r[0] is not None and (h, a) != (r[0], r[1]):
            n_idd += 1; sor.append(f"iddaa resmi sonuç {r[0]}-{r[1]}")
        if h < x["m1"] or a < x["m2"]:
            n_imk += 1; sor.append(f"İMKÂNSIZ: maç içinde {x['m1']}-{x['m2']} görülmüş")
    if sor:
        print(f"❌ {iid} {str(x['mac'])[:40]:40} kayıt {', '.join(f'{h}-{a}' for h, a in x['kay'])} · {' · '.join(sor)} · ({'/'.join(sorted(x['tablo']))})")
print(f"\nözet: iddaa resmi sonuçla uyuşmayan {n_idd} · imkânsız (maç içi skordan az) {n_imk} · çift kayıt {n_cok} · toplam maç {len(M)}")
