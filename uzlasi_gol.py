"""29.12 (SADECE OKUR): Uzlaşı futbol sinyallerinde sinyalden sonra ne kadar sürede gol geldi? Gol gecikmesi payı.
Sinyal: data/iddaa_uzlasi.db s · skor zaman çizelgesi: data/ucuz_bot.db skor (iid, t, g1, g2).
Gruplar: sinyalden sonra ≤120 sn gol (gecikme şüphesi) · 2-10 dk · 10 dk+ ya da gol yok. Her grupta MS sonucu tuttu mu + iddaa ROI."""
import sqlite3, sys
K = "/root/Volkano-Sinyal/data/"
c = sqlite3.connect(f"file:{K}iddaa_uzlasi.db?mode=ro", uri=True)
kol = [x[1] for x in c.execute("PRAGMA table_info(s)")]
print("kolonlar:", kol)
sec = next((x for x in ("sec", "taraf", "secim") if x in kol), None)
hk, ak = next(((h, a) for h, a in (("h", "a"), ("ft_h", "ft_a"), ("sh", "sa")) if h in kol and a in kol), (None, None))
fk = "fark" if "fark" in kol else None
ok_ = next((x for x in ("idd", "oran", "iddaa") if x in kol), None)
if not (sec and hk):
    sys.exit("taraf/sonuç kolonu bulunamadı")
print("pazarlar:", c.execute("SELECT pazar, COUNT(*) FROM s GROUP BY pazar").fetchall(), "· sec örnek:", [x[0] for x in c.execute("SELECT DISTINCT sec FROM s LIMIT 8")])
R = c.execute(f"SELECT iid, t, g1, g2, {sec}, {hk}, {ak}, {fk or 'NULL'}, {ok_ or 'NULL'} FROM s WHERE {hk} IS NOT NULL AND (pazar IN ('MS','1','ms','Maç Sonucu') OR {sec} IN ('1','X','2','0'))").fetchall()
u = sqlite3.connect(f"file:{K}ucuz_bot.db?mode=ro", uri=True)
G = {"≤2 dk gol": [], "2-10 dk gol": [], "10 dk+ / gol yok": []}
for iid, t, g1, g2, s_, h, a, f, o in R:
    x = u.execute("SELECT t, g1, g2 FROM skor WHERE iid=? AND t > ? AND (g1 != ? OR g2 != ?) ORDER BY t LIMIT 1", (iid, t, g1, g2)).fetchone()
    d = (x[0] - t) if x else None
    grp = "≤2 dk gol" if d is not None and d <= 120 else "2-10 dk gol" if d is not None and d <= 600 else "10 dk+ / gol yok"
    s_ = str(s_).strip().upper().replace("0", "X")
    kaz = (h > a and s_ in ("1", "MS 1")) or (h == a and s_ in ("X", "MS X")) or (h < a and s_ in ("2", "MS 2"))
    G[grp].append((kaz, f, o))
print(f"sonuçlu sinyal {len(R)}\n")
for fe, ad in ((None, "TÜM"), (0.20, "fark ≥ 0.20 (botun kuralı)")):
    print(f"== {ad}")
    F = {g: [z for z in L if fe is None or (z[1] is not None and abs(z[1]) >= fe)] for g, L in G.items()}
    top = max(1, sum(len(v) for v in F.values()))
    for g, L in F.items():
        if not L:
            continue
        w = sum(z[0] for z in L); P = [z for z in L if z[2]]
        roi = f" · iddaa ROI {100*sum((z[2]-1) if z[0] else -1 for z in P)/len(P):+.0f}%" if P else ""
        print(f"  {g:18} {len(L):4} (%{100*len(L)/top:.0f}) · tuttu %{100*w/len(L):.0f}{roi}")
