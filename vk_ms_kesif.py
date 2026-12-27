"""Volkano CANLI maç sonucu pazarı keşfi — SADECE OKUR. python3 vk_ms_kesif.py chaves
Uzlaşı kaydındaki maçı (iid) Betradar yoluyla (vk_canli._vk_betradar = botun canlı yolu) ve isim yoluyla (joe) çeker, pazarları yazar."""
import sys, sqlite3
sys.path.insert(0, "/root/Volkano-Sinyal"); import vk_canli as K, joe
ara = " ".join(sys.argv[1:]).lower()
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/iddaa_uzlasi.db?mode=ro", uri=True)
r = next((x for x in c.execute("SELECT iid, mac, g1, g2, t, dk FROM s ORDER BY t DESC") if ara in x[1].lower()), None)
if not r:
    print("uzlaşı kaydında yok:", ara); sys.exit()
iid, mac, g1, g2, t, dk = r
print("maç", mac, "iid", iid, "kayıt skoru", g1, g2, "dk", dk)
pz, e, m = K._vk_betradar({"mac": mac, "iid": iid, "g1": g1, "g2": g2, "key": f"{iid}|kesif"})
print("\n== BETRADAR (canlı yol):", "VAR" if pz else "YOK")
for mid in sorted(pz or {}, key=lambda s: (len(s), s)):
    for bl, sec in list(pz[mid].items())[:3]:
        print(f"  pazar {mid:>5} çizgi {bl!r:8} " + " ".join(f"{n}={v['od']}" for n, v in list(sec.items())[:4]))
ev, dep = mac.split(" - ", 1)
try:
    J = joe._vk_pazarlar(ev, dep, t - 60 * (int(dk) if str(dk).isdigit() else 45), ham=True)
    jp = J[0] if isinstance(J, tuple) else J
except Exception as ex:
    jp = None; print("joe hata", repr(ex)[:120])
print("\n== JOE (isimle) pazar 1:", (jp or {}).get("1") if jp else "YOK")
