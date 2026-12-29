"""30.12 kullanıcı: NowGoal'da izlediğimiz ~33 büronun (WATCH_BOOKS) maç maç açılış/kapanış 1X2 oranları + Kelly + sonuç. SADECE OKUR.
Kaynak: nowgoal.db ng_match.odds_json (yoksa market_json.odds) -> 'watch'. Uzun biçim CSV (her satır = maç × büro).
Çıktı: /root/Volkano-Sinyal/static/buro33.zip (buro33.csv + ACIKLAMA.txt)"""
import csv, io, json, sqlite3, zipfile, os
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True)
kol = [x[1] for x in c.execute("PRAGMA table_info(ng_match)")]
oj = "odds_json" if "odds_json" in kol else "NULL"
buf = io.StringIO(); w = csv.writer(buf)
w.writerow(["mid", "ev", "dep", "lig", "baslama_utc", "buro", "grup", "acilis_1", "acilis_X", "acilis_2", "kapanis_1", "kapanis_X", "kapanis_2",
            "kapanis_marjsiz_p1", "p_X", "p_2", "kayma_p1", "kayma_pX", "kayma_p2", "kelly_1", "kelly_X", "kelly_2", "ms_ev", "ms_dep"])
n = m = 0; B = set()
for mid, h, a, lig, ko, o_js, mk, fh, fa in c.execute(f"SELECT mid, home, away, league_ng, kickoff_utc, {oj}, market_json, ft_h, ft_a FROM ng_match"):
    of = None
    try:
        of = json.loads(o_js) if o_js else None
        if not (of and of.get("watch")):
            of = (json.loads(mk) or {}).get("odds") if mk else None
    except Exception:
        continue
    W = (of or {}).get("watch") or {}
    if not W:
        continue
    m += 1
    for b, x in W.items():
        o, cu, p, d, k = (x.get("o") or [None] * 3), (x.get("c") or [None] * 3), (x.get("p") or [None] * 3), (x.get("d") or [None] * 3), (x.get("k") or [None] * 3)
        w.writerow([mid, h, a, lig, ko, b, x.get("g"), *o[:3], *cu[:3], *p[:3], *d[:3], *list(k)[:3], fh, fa]); n += 1; B.add(b)
os.makedirs("/root/Volkano-Sinyal/static", exist_ok=True)
with zipfile.ZipFile("/root/Volkano-Sinyal/static/buro33.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("buro33.csv", buf.getvalue())
    z.writestr("ACIKLAMA.txt", f"NowGoal izlenen bürolar: {len(B)} büro, {m} maç, {n} satır.\nBürolar: {', '.join(sorted(B))}\n"
               "acilis/kapanis = 1X2 oranları (kapanış = maça ≥5 dk kalana kadar son kayıt), kapanis_marjsiz_p = marjsız ihtimal, kayma = kapanış − açılış ihtimal farkı,\n"
               "kelly = NowGoal Kelly endeksi, grup = keskin/gözlemci vb., ms_ev/ms_dep = maç sonucu (boşsa sonuç yok).")
print(f"büro {len(B)} · maç {m} · satır {n} · {os.path.getsize('/root/Volkano-Sinyal/static/buro33.zip')/1e6:.1f} MB"); print(", ".join(sorted(B)))
