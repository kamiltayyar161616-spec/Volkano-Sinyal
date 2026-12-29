"""30.12 kullanıcı: MAÇ ÖNCESİ kaydedilen her şeyi tek dosyada indir. SADECE OKUR.
- data/ altındaki bütün .db ve .json dosyaları taranır; CANLI kayıtlar (ad listesi aşağıda) hariç tutulur.
- nowgoal.db çok büyük olduğu için ayrıca okunur CSV'ye çevrilir (oranlar + Volkano + sonuç; istatistik JSON'ları hariç), ham db eklenmez.
- 250 MB'tan büyük tek dosya eklenmez (listede belirtilir). Hepsi /root/Volkano-Sinyal/static/mac_oncesi_tum.zip
- ICINDEKILER.txt: her dosya, boyutu, tabloları ve satır sayıları."""
import csv, glob, io, json, os, sqlite3, sys, time, zipfile
K = "/root/Volkano-Sinyal/data"
CANLI = ("ucuz_bot", "iddaa_sinyal", "iddaa_uzlasi", "uzlasi_basket", "alt_vk", "bingo", "canli", "ani", "baski", "basket_bot", "basket_canli",
         "pin_", "xb_sapma", "karar", "istat", "desen_canli", "live", "dakpazar")
MAKS = 250e6
OUT = "/root/Volkano-Sinyal/static/mac_oncesi_tum.zip"
os.makedirs(os.path.dirname(OUT), exist_ok=True)
D = [p for p in glob.glob(K + "/**/*", recursive=True) if os.path.isfile(p) and p.endswith((".db", ".json", ".jsonl"))]
D += [p for p in ("/root/iddaa-bot/deger_tablo.json", "/root/iddaa-bot/deger_kayit.jsonl") if os.path.exists(p)]
icerik, alinan, atlanan = [], [], []
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(D):
        ad = os.path.basename(p).lower()
        if any(c in ad for c in CANLI) or ad.endswith(("-wal", "-shm", ".tmp")):
            atlanan.append(f"{p} (canlı)"); continue
        bt = os.path.getsize(p)
        if ad == "nowgoal.db":
            c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
            buf = io.StringIO(); w = csv.writer(buf)
            w.writerow(["mid", "ev", "dep", "lig", "baslama_utc", "uzlasi_kaynak", "uzlasi_p1", "uzlasi_pX", "uzlasi_p2", "keskin_acilis", "keskin_kapanis",
                        "ortalama_acilis", "ortalama_kapanis", "pinnacle_acilis", "pinnacle_kapanis", "buro_sayisi", "volkano_1", "volkano_X", "volkano_2", "volkano_lig", "ms_ev", "ms_dep"])
            n = 0
            for r in c.execute("SELECT mid, home, away, league_ng, kickoff_utc, market_json, volkano_json, ft_h, ft_a FROM ng_match WHERE market_json IS NOT NULL OR volkano_json IS NOT NULL"):
                try:
                    m = json.loads(r[5]) if r[5] else {}; v = json.loads(r[6]) if r[6] else {}; o = m.get("odds") or {}
                    p_ = m.get("p") or [None] * 3; vo = v.get("odds") or [None] * 3
                    w.writerow([r[0], r[1], r[2], r[3], r[4], m.get("src"), *p_[:3], o.get("sharp_open"), o.get("sharp_cur"), o.get("cons_open"), o.get("cons_cur"),
                                o.get("pin_open"), o.get("pin_cur"), o.get("n_books"), *vo[:3], v.get("league"), r[7], r[8]])
                    n += 1
                except Exception:
                    continue
            z.writestr("nowgoal_mac_oncesi.csv", buf.getvalue())
            icerik.append(f"nowgoal_mac_oncesi.csv  (nowgoal.db'den, {n} maç: uzlaşı/keskin/Pinnacle açılış-kapanış 1X2 ihtimalleri, Volkano 1X2, sonuç)")
            continue
        if bt > MAKS:
            atlanan.append(f"{p} ({bt/1e6:.0f} MB, çok büyük)"); continue
        rel = os.path.relpath(p, "/root")
        z.write(p, rel)
        bilgi = f"{rel}  {bt/1e6:.2f} MB"
        if ad.endswith(".db"):
            try:
                c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
                T = [t for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
                bilgi += "  tablolar: " + ", ".join(f"{t}({c.execute(f'SELECT COUNT(*) FROM [{t}]').fetchone()[0]})" for t in T)
            except Exception as e:
                bilgi += f"  (okunamadı: {e})"
        icerik.append(bilgi); alinan.append(p)
    z.writestr("ICINDEKILER.txt", "MAÇ ÖNCESİ KAYITLAR — " + time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()) + "\n\n" + "\n".join(icerik)
               + "\n\nEKLENMEYENLER:\n" + "\n".join(atlanan))
print("\n".join(icerik)); print("\nEKLENMEYEN", len(atlanan)); print(f"\n{OUT} {os.path.getsize(OUT)/1e6:.1f} MB")
