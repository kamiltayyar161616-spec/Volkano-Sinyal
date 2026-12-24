"""Avcı: sinyal takımı kazandı / berabere / kaybetti dağılımı oran bandına göre (kullanıcı: yüksek oranlılar kazanmıyor ama kaybetmiyor da). SADECE OKUR."""
import re, sqlite3
from collections import Counter
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/avci/avci.db?mode=ro", uri=True)
T = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
print("tablolar", T)
st = "sinyal" if "sinyal" in T else next(t for t in T if "sinyal" in t and not t.startswith("vk"))
print("sinyal tablosu", st, [r[1] for r in c.execute(f"PRAGMA table_info({st})")])
print("örnek sonuc", c.execute(f"SELECT sonuc FROM {st} WHERE sonuc IS NOT NULL LIMIT 3").fetchall())
for ad, q in (("<2.50", "b.oran<2.5"), ("2.50-3.50", "b.oran>=2.5 AND b.oran<3.5"), ("3.50-6", "b.oran>=3.5 AND b.oran<6"), ("6+", "b.oran>=6")):
    C = Counter()
    for taraf, son in c.execute(f"SELECT b.taraf, s.sonuc FROM bahis b JOIN {st} s ON s.mid=b.mid AND s.taraf=b.taraf "
                                f"WHERE b.durum IN ('kazandı','kaybetti') AND b.taraf IN ('1','2') AND {q}"):
        m = re.search(r"(\d+)\s*[-:]\s*(\d+)", str(son or ""))
        if not m:
            C["?"] += 1; continue
        h, a = int(m[1]), int(m[2])
        C["kazandı" if (h > a if taraf == "1" else a > h) else "berabere" if h == a else "kaybetti"] += 1
    n = C["kazandı"] + C["berabere"] + C["kaybetti"]
    if n:
        print(f"{ad:<10} n {n:>3} · kazandı {100*C['kazandı']/n:.0f}% · berabere {100*C['berabere']/n:.0f}% · kaybetti {100*C['kaybetti']/n:.0f}% · KAYBETMEDİ {100*(C['kazandı']+C['berabere'])/n:.0f}%" + (f" · sonucsuz {C['?']}" if C["?"] else ""))
