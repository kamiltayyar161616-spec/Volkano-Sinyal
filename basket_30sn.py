"""Basket: skor 60 yerine 30 sn sabit olsaydı kaç ucuz Alt bahsi daha olurdu? SADECE OKUR (yaklaşık — geçmiş).
an tablosu (iddaa ana çizgi değiştikçe yazılan tur kaydı) içinden: skor 30-60 sn duruyorken herhangi bir Alt değeri ≤0.66 olan duruşlar.
Aynı duruşta (aynı maç + skor) 60 sn ucuz Alt sinyali GELMEDİYSE = kaçan. an her turda yazılmadığı için bu bir ALT SINIR.
Sonuç: maç sonu skoruna göre sinyal baremi ve +3 barem (oran bilinmiyor, sadece isabet)."""
import json, sqlite3
from collections import defaultdict
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/basket.db?mode=ro", uri=True)
son = {i: (se, sd) for i, se, sd in c.execute("SELECT iid, se, sd FROM olay WHERE bitti=1")}
sin = {(i, se, sd) for i, se, sd in c.execute("SELECT iid, se, sd FROM sinyal WHERE tip='ucuz' AND taraf='Alt'")}
t_ilk = c.execute("SELECT MIN(t) FROM sinyal WHERE tip='ucuz'").fetchone()[0] or 0
R = defaultdict(list)
for iid, t, se, sd, mer in c.execute("SELECT iid, t, se, sd, merdiven FROM an WHERE t >= ? ORDER BY iid, t", (t_ilk,)):
    R[iid].append((t, se, sd, mer))
kac, bul = {}, 0
for iid, L_ in R.items():
    deg_t, onceki = None, None
    for t, se, sd, mer in L_:
        if (se, sd) != onceki:
            deg_t, onceki = t, (se, sd)
            continue
        s = t - deg_t
        if not (30 <= s < 60) or (iid, se, sd) in kac:
            continue
        try:
            D = json.loads(mer).get("deger") or {}
        except Exception:
            continue
        al = [(v[3], k) for k, v in D.items() if not k.startswith("64|") and v[3] is not None and v[3] <= 0.66]
        if al:
            bul += 1
            dv, k = min(al)
            st, L = k.split("|")
            kac[(iid, se, sd)] = (int(st), float(L), s, (iid, se, sd) in sin)
yeni = {k: v for k, v in kac.items() if not v[3]}
print(f"30-60 sn duruşta ucuz Alt görülen duruş: {len(kac)} · bunlardan 60 sn sinyali de gelen: {len(kac) - len(yeni)} · KAÇAN (30 sn'de ek bahis): {len(yeni)}")
print(f"(an tablosu her turu yazmadığı için gerçek sayı bundan fazla olabilir · veri {len(R)} maç)")
for ad, X in (("KAÇAN duruşlar", yeni), ("60 sn sinyali de gelenler", {k: v for k, v in kac.items() if v[3]})):
    n = t0 = t3 = 0
    for (iid, se, sd), (st, L, s, _) in X.items():
        if iid not in son:
            continue
        fs, fd = son[iid]
        top = {140: fs + fd, 615: fs, 616: fd}.get(st)
        if top is None:
            continue
        n += 1; t0 += top < L; t3 += top < L + 3
    if n:
        print(f"{ad}: sonuçlanan {n} · sinyal baremi Alt isabet {100*t0/n:.0f}% · +3 barem isabet {100*t3/n:.0f}%")
