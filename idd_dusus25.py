"""iddaa %25+ oran düşüşleri nasıl sonuçlanıyor — SADECE OKUR.
Kaynak 1: data/iddaa_ani.db 'dusen' (ANİ sinyalindeki her düşen seçenek: once -> oran, dus, kaz) — maç önü + canlı, bütün pazarlar.
ROI iddaa oranıyla (düşmüş oran, vergi yok). 'beklenen' = 1/oran (iddaa'nın kendi ihtimali, marjlı).
Kaynak 2: data/acilis.db — sadece yapı örneği (maç önü son oran -> canlı ilk oran), sonraki adım için.
Kullanım: python3 idd_dusus25.py [eşik=0.25]"""
import json, sqlite3, sys
from collections import defaultdict
E = float(sys.argv[1]) if len(sys.argv) > 1 else 0.25
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/iddaa_ani.db?mode=ro", uri=True)
sk = [r[1] for r in c.execute("PRAGMA table_info(sinyal)")]
print("sinyal kolon:", sk)
print("dusen örnek:", c.execute("SELECT st, sov, pazar, sec, once, oran, dus, kaz FROM dusen LIMIT 3").fetchall())
mx = c.execute("SELECT MIN(dus), MAX(dus), AVG(dus) FROM dusen").fetchone()
print("dus aralığı (min/max/ort):", mx)
yuzde = (mx[1] or 0) > 1.5        # dus % olarak mı (ör. 27.0) yoksa oran olarak mı (0.27)
esik = E * 100 if yuzde else E
tarih = c.execute("SELECT datetime(MIN(t),'unixepoch','+3 hours'), datetime(MAX(t),'unixepoch','+3 hours') FROM sinyal").fetchone()
print("veri dönemi:", tarih)
R = c.execute("""SELECT s.tur, d.pazar, d.sec, d.once, d.oran, d.dus, d.kaz, s.iid FROM dusen d JOIN sinyal s ON s.id=d.sid
                 WHERE d.dus >= ? AND d.kaz IS NOT NULL AND d.oran > 1""", (esik,)).fetchall()
print(f"\n%{round(E*100)}+ düşen, sonuçlu: {len(R)} seçenek · {len({r[7] for r in R})} maç")


def tablo(ad, f, enaz=5):
    G = defaultdict(list)
    for r in R:
        G[f(r)].append(r)
    print(f"\n== {ad} ==\n{'grup':<34}{'n':>5}{'maç':>5}{'tuttu':>7}{'beklenen':>9}{'ort oran':>9}{'ROI':>7}")
    for k in sorted(G, key=lambda k: -len(G[k])):
        L = G[k]
        if len(L) < enaz:
            continue
        w = sum(1 for x in L if x[6]); roi = sum((x[4] - 1) if x[6] else -1 for x in L) / len(L)
        print(f"{str(k)[:34]:<34}{len(L):>5}{len({x[7] for x in L}):>5}{100*w/len(L):>6.0f}%{100*sum(1/x[4] for x in L)/len(L):>8.0f}%{sum(x[4] for x in L)/len(L):>9.2f}{100*roi:>+6.0f}%")


tablo("TÜR (maç önü / canlı)", lambda r: r[0])
tablo("DÜŞÜŞ BANDI", lambda r: (r[0], "a %25-35" if r[5] < (35 if yuzde else .35) else "b %35-50" if r[5] < (50 if yuzde else .50) else "c %50+"))
tablo("ORAN (düşmüş) BANDI", lambda r: (r[0], "a <1.50" if r[4] < 1.5 else "b 1.50-2.00" if r[4] < 2 else "c 2.00-3.00" if r[4] < 3 else "d 3.00-6.00" if r[4] < 6 else "e 6+"))
tablo("PAZAR", lambda r: (r[0], r[1]), enaz=8)
tablo("PAZAR × SEÇENEK", lambda r: (r[0], r[1], r[2]), enaz=8)

a = sqlite3.connect("file:/root/Volkano-Sinyal/data/acilis.db?mode=ro", uri=True)
r = a.execute("SELECT on_o, cn_o, h, a, durum, datetime(bas,'unixepoch','+3 hours') FROM m WHERE cn_o IS NOT NULL AND h IS NOT NULL LIMIT 1").fetchone()
print("\n-- acilis.db örnek (maç önü son / canlı ilk) --")
print(" sonuçlu maç:", a.execute("SELECT COUNT(*) FROM m WHERE cn_o IS NOT NULL AND h IS NOT NULL").fetchone()[0], "· dönem", a.execute("SELECT datetime(MIN(bas),'unixepoch','+3 hours'), datetime(MAX(bas),'unixepoch','+3 hours') FROM m").fetchone())
if r:
    print(" on_o:", str(r[0])[:400]); print(" cn_o:", str(r[1])[:400]); print(" sonuç:", r[2:])
