"""30.12: mac_oncesi_tum.zip 264 MB -> telefonda/yapay zekâda açılmıyor. KÜÇÜK sürüm (hedef < 40 MB). SADECE OKUR.
İçerik: nowgoal_mac_oncesi.csv + buro33.csv + 20 MB altındaki maç öncesi .db/.json dosyaları + Avcı sinyal/bahis tabloları CSV (avci.db 96 MB yerine).
Büyükler (picks, basket, vk_avci, kelly, oracle_log, skor_x, xbet, m7 arşivleri, toto cache, bingo) ayrı istenirse tek tek verilir."""
import csv, io, os, sqlite3, zipfile
B = "/root/Volkano-Sinyal/static/mac_oncesi_tum.zip"; OUT = "/root/Volkano-Sinyal/static/mac_oncesi_kucuk.zip"
big = zipfile.ZipFile(B)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    alinan = []
    for i in big.infolist():
        n = i.filename
        if n in ("nowgoal_mac_oncesi.csv", "ICINDEKILER.txt") or (i.file_size < 20e6 and "bingo" not in n and "cache" not in n):
            z.writestr(n, big.read(n)); alinan.append(f"{i.file_size/1e6:7.1f} MB  {n}")
    if os.path.exists("/root/Volkano-Sinyal/static/buro33.zip"):
        b33 = zipfile.ZipFile("/root/Volkano-Sinyal/static/buro33.zip")
        for n in b33.namelist():
            z.writestr("buro33/" + n, b33.read(n)); alinan.append(f"         buro33/{n}")
    a = "/root/Volkano-Sinyal/data/avci/avci.db"
    if os.path.exists(a):
        c = sqlite3.connect(f"file:{a}?mode=ro", uri=True)
        for t in ("sinyal", "bahis", "vk_sinyal", "vk_bahis"):
            try:
                cur = c.execute(f"SELECT * FROM {t}"); buf = io.StringIO(); w = csv.writer(buf)
                w.writerow([d[0] for d in cur.description]); w.writerows(cur.fetchall())
                z.writestr(f"avci/{t}.csv", buf.getvalue()); alinan.append(f"         avci/{t}.csv")
            except Exception as e:
                alinan.append(f"         avci/{t} yok ({e})")
print("\n".join(alinan)); print(f"\n{OUT}  {os.path.getsize(OUT)/1e6:.1f} MB")
