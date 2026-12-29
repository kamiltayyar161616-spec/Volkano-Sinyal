"""29.12 kullanıcı: İddaa Sinyal'in BÜTÜN verisini tek dosyada dışa aktar (başka bir yapay zekâya vermek için). SADECE OKUR.
İçerik: iddaa_sinyal.db tüm tablolar (s = sinyaller, kupon = sanal Volkano kuponları, xb = 1xBet takibi), kural dosyası, sayfa JSON'u,
alt_vk.db (alternatif sinyal Volkano takım golü kaydı), kolon açıklamaları. Çıktı: /root/disa/iddaa_sinyal_tum.json"""
import json, os, sqlite3, time
K = "/root/Volkano-Sinyal/data/"
os.makedirs("/root/disa", exist_ok=True)
out = {"olusturuldu": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "aciklama": {
    "s": "her sinyal. t=unix sn (UTC), dk=dakika, g1/g2=sinyal anı skor, yon=EV/DEP gol beklenen takım, n=güç (2 dk içinde aynı yönde farklı ucuz iddaa seçeneği sayısı), "
         "sec=ucuz seçenekler, kural=parametre (güç·dk bandı·durum), tut=geçmiş isabet %, min_oran=başa baş oran, pin=Pinnacle ihtimali (takım golü), "
         "gol_sn=sinyalden sonraki ilk gole kadar sn, gol_yon=golü atan, h/a=maç sonu skor, kaz=takım sinyalden sonra gol attı mı (1/0), tip=ana/deneme, "
         "vk_cz/vk_ust=Volkano 'maçta 2 gol daha' Üst çizgisi ve oranı",
    "kupon": "sanal Volkano kuponu (0-30 dk ana sinyal -> Üst skor+1.5), yarım Kelly, 100 € kasa",
    "xb": "sinyalden sonra 1xBet oranı takibi (ofs = sn)",
    "alt_vk": "alternatif sinyal (takım gol atar) Volkano takım toplam Üst oranı, ofs 0 / 60 sn (29.12'den itibaren)",
    "kural": "parametre taraması sonucu çalışan kurallar"}}
c = sqlite3.connect(f"file:{K}iddaa_sinyal.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
    out[t] = [dict(r) for r in c.execute(f"SELECT * FROM {t}")]
for ad, yol in (("kural", K + "iddaa_sinyal_kural.json"), ("sayfa", K + "iddaa_sinyal.json")):
    try:
        out[ad] = json.load(open(yol))
    except Exception as e:
        out[ad] = f"yok: {e}"
if os.path.exists(K + "alt_vk.db"):
    a = sqlite3.connect(f"file:{K}alt_vk.db?mode=ro", uri=True); a.row_factory = sqlite3.Row
    out["alt_vk"] = [dict(r) for r in a.execute("SELECT * FROM v")]
yol = "/root/disa/iddaa_sinyal_tum.json"
json.dump(out, open(yol, "w"), ensure_ascii=False, default=str)
print("yazıldı", yol, f"{os.path.getsize(yol)/1e6:.1f} MB", {k: len(v) for k, v in out.items() if isinstance(v, list)})
