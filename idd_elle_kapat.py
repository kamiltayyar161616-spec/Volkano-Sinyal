"""24.12: takılan İddaa Sinyal kayıtlarını DOĞRULANMIŞ sonuçla kapat (tek seferlik).
River Plate - Belgrano 4-0 (Trofeo de Campeones 19.12, basın) · Nottingham Forest U21 - Dortmund II 2-0 (PLIC 21.12, basın)
Jeddah - Al Anwar 2-1 (ucuz_bot canlı skoru maç sonuna kadar; Volkano botunun Üst 1.5 bahsi de ödendi) -> kupon.
Sonucu bulunamayanlar (Al-Jabalain 23.12, Verona U20 17.12, Portadown U20 15.12) dokunulmaz."""
import sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import iddaa_sinyal as I
c = I.db()
SON = {3482223: (4, 0), 3490398: (2, 0)}
for key, iid, yon, g1, g2 in c.execute("SELECT key, iid, yon, g1, g2 FROM s WHERE iid IN (3482223, 3490398) AND kaz IS NULL").fetchall():
    h, a = SON[iid]
    kaz = (h > g1) if yon == "EV" else (a > g2)
    c.execute("UPDATE s SET h=?, a=?, kaz=? WHERE key=?", (h, a, int(kaz), key))
    I.kupon_kapat(c, key, h, a)
    print("sinyal kapandı", key, f"{h}-{a}", "kazandı" if kaz else "kaybetti")
for key in [k for (k,) in c.execute("SELECT key FROM kupon WHERE key='3494370|DEP|1-0' AND durum='açık'")]:
    I.kupon_kapat(c, key, 2, 1)
    print("kupon kapandı", key, c.execute("SELECT durum, getiri FROM kupon WHERE key=?", (key,)).fetchone())
c.commit()
print("açık kupon:", c.execute("SELECT key, mac, durum FROM kupon WHERE durum='açık'").fetchall())
