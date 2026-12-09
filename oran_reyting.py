"""09.12 — soccer-rating "Odds Rating" fikrini KENDİ verimizle kur ve test et (SADECE OKUR). Kaynak: 7M arşivi (data/m7_arsiv.db),
Asya handikabı açılış + kapanış çizgileri ve skor.
1) PİYASA REYTİNGİ: her takımın gücü, geçmiş maçlarının KAPANIŞ handikap çizgisinden öğrenilir (Elo benzeri, çizgi üzerinden):
     beklenen çizgi = güç_ev − güç_dep + ev avantajı ; her maçtan sonra hata kadar düzeltilir (k).
2) ORAN REYTİNGİ (sapma) = bu maçın AÇILIŞ çizgisi − beklenen çizgi (gol cinsinden, ev sahibi gözüyle).
     sapma > 0: piyasa ev sahibini geçmişine göre DAHA GÜÇLÜ fiyatlamış (ev "yıldızlı", deplasman "kalın")
     sapma < 0: ev sahibi geçmişine göre UCUZ (ev "kalın")
3) DÖNÜM NOKTASI: |sapma| büyük (0.5 / 0.75+ gol)
4) TERS STRATEJİ: geçmişine göre ucuz tarafı (kalın) KAPANIŞ handikabından oyna — ROI kapanış oranıyla.
Ayrıca aynı yöne kapanışa kadar oran hareketi (açılış → kapanış) ile birlikte bakılır.
  python3 oran_reyting.py [büro=PINNACLE] [k=0.08] [min_mac=6]
Eğitim/sınama: tarih sırasına göre ilk %60 / son %40 ayrı gösterilir (aşırı uyum kontrolü)."""
import json
import re
import sqlite3
import sys
from collections import defaultdict

import m7_arsiv as M

BURO = sys.argv[1] if len(sys.argv) > 1 else "Pinnacle Sports"      # arşivdeki adlar: 'Pinnacle Sports', 'SBOBET', '1xbet', 'Bet365' ...
K = float(sys.argv[2]) if len(sys.argv) > 2 else 0.08
MIN_MAC = int(sys.argv[3]) if len(sys.argv) > 3 else 6
GEN = re.compile(r"(?i)\bU\d\d\b|women|\(w\)|reserve|youth|\bII\b|jong|primavera")


def ah_sonuc(fark, cizgi):
    """fark = ev golü − dep golü, cizgi = ev sahibine verilen handikap (ev +cizgi alır). Dönüş: ev tarafı için 1 / 0.5 / 0 / -0.5 / -1"""
    def tek(c):
        v = fark + c
        return 1 if v > 0 else -1 if v < 0 else 0
    q = round(cizgi * 4) / 4
    if abs(q * 2 - round(q * 2)) > 1e-9:      # çeyrek çizgi -> ikiye böl
        return (tek(q - 0.25) + tek(q + 0.25)) / 2
    return tek(q)


def kar(s, oran):
    """s: 1, 0.5, 0, -0.5, -1 -> 1 birimlik bahis net kâr"""
    if s >= 1:
        return oran - 1
    if s == 0.5:
        return (oran - 1) / 2
    if s == 0:
        return 0
    if s == -0.5:
        return -0.5
    return -1


def main():
    c = sqlite3.connect(f"file:{M.DB}?mode=ro", uri=True, timeout=30)
    R = c.execute("SELECT id, ta, tb, lig, ko, skor, ah, goller FROM mac WHERE ah IS NOT NULL AND ah != '{}'").fetchall()
    c.close()
    L = []
    for i, ta, tb, lig, ko, sk, ah, gl in R:
        try:
            s = M.skor_al(sk, gl, M._ko_tahmin(ko, "{}")) if hasattr(M, "skor_al") else sk
        except Exception:
            s = sk
        m = re.match(r"^(\d+)-(\d+)$", s or "")
        A_ = json.loads(ah) or {}
        o = A_.get(BURO) or next((v for k_, v in A_.items() if k_.lower() == BURO.lower()), None)
        if not m or not o or not ko or not ta or not tb:
            continue
        try:
            Li, hi, ai = float(o["ilk"][1]), float(o["ilk"][2]), float(o["ilk"][3])
            Lk, hk, ak = float(o["kap"][1]), float(o["kap"][2]), float(o["kap"][3])
        except (KeyError, ValueError, TypeError, IndexError):
            continue
        if min(hi, ai, hk, ak) <= 1:
            continue
        L.append({"ko": ko, "ev": ta.strip(), "dep": tb.strip(), "lig": lig or "", "h": int(m.group(1)), "a": int(m.group(2)),
                  "Li": Li, "Lk": Lk, "hk": hk, "ak": ak, "gen": bool(GEN.search(f"{lig} {ta} {tb}"))})
    L.sort(key=lambda x: x["ko"])
    # çizgi işareti: 7M'de çizgi "ev sahibi verir" mi "alır" mı? veriden bul (çizgi ile gol farkı ilişkisi)
    import statistics
    kor = statistics.correlation([x["Lk"] for x in L], [x["h"] - x["a"] for x in L]) if len(L) > 50 else -1
    isaret = 1 if kor < 0 else -1     # isaret*çizgi = ev sahibine verilen handikap (+ alır). favori ev -> negatif
    print(f"\n=== ORAN REYTİNGİ testi · büro {BURO} · {len(L)} maç (skorlu, açılış+kapanış handikabı) · k={K} · çizgi-gol korelasyonu {kor:+.2f} ===")
    for x in L:
        x["ci"], x["ck"] = isaret * x["Li"], isaret * x["Lk"]          # ev sahibine verilen handikap (açılış / kapanış)

    guc, n_mac = defaultdict(float), defaultdict(int)
    gecmis = defaultdict(list)          # takım -> [güç geçmişi] (dönüm noktası için)
    sezon_n = defaultdict(int)          # (takım, sezon) -> o sezondaki maç sırası
    ev_av = -0.35                                                       # beklenen: ev sahibi ~0.35 gol verir (öğrenilir)
    S = []
    for x in L:
        e, d = x["ev"], x["dep"]
        bek = -(guc[e] - guc[d]) + ev_av                                # beklenen handikap (ev sahibine verilen)
        sz = int(x["ko"][:4]) - (1 if int(x["ko"][5:7]) < 7 else 0)       # sezon: Temmuz başlar
        x["hafta"] = max(sezon_n[(e, sz)], sezon_n[(d, sz)]) + 1
        sezon_n[(e, sz)] += 1; sezon_n[(d, sz)] += 1
        def trend(t):
            g_ = gecmis[t]
            return (g_[-1] - g_[-6]) if len(g_) >= 6 else 0.0          # son 5 maçta piyasa gücü değişimi (gol)
        x["tr_ev"], x["tr_dep"] = trend(e), trend(d)
        if n_mac[e] >= MIN_MAC and n_mac[d] >= MIN_MAC:
            x["sapma"] = bek - x["ci"]                                  # >0: açılış ev'e beklenenden AZ handikap veriyor = ev daha güçlü fiyatlanmış
            x["hareket"] = x["ck"] - x["ci"]                            # <0: kapanışa doğru ev'e para (handikap ev aleyhine büyüdü)
            S.append(x)
        hata = (-(x["ck"] - ev_av)) - (guc[e] - guc[d])                   # kapanış çizgisinden öğren (güç farkı = −(handikap − ev avantajı))
        guc[e] += K * hata; guc[d] -= K * hata
        ev_av += 0.002 * ((x["ck"]) - ev_av)
        n_mac[e] += 1; n_mac[d] += 1
        gecmis[e].append(guc[e]); gecmis[d].append(guc[d])
    print(f"reytingli (iki takım da {MIN_MAC}+ geçmiş maç): {len(S)} · öğrenilen ev avantajı {ev_av:+.2f} gol")

    def oyna(x, taraf):
        """taraf 'ev'/'dep' -> KAPANIŞ handikabıyla (s, oran)"""
        s = ah_sonuc(x["h"] - x["a"], x["ck"])
        return (s, x["hk"]) if taraf == "ev" else (-s, x["ak"])

    def satir(ad, X):
        if not X:
            print(f"  {ad:<58} —"); return
        n = len(X)
        def ozet(Y):
            if not Y:
                return 0, 0
            return 100 * sum(1 for s, _ in Y if s > 0) / len(Y), 100 * sum(kar(s, o) for s, o in Y) / len(Y)
        w, r = ozet(X)
        y = int(n * 0.6)
        _, r1 = ozet(X[:y]); _, r2 = ozet(X[y:])
        isaret_ = "✅" if r >= 5 and r1 > 0 and r2 > 0 else "🟡" if r > 0 else "❌"
        print(f"  {isaret_} {ad:<56} n {n:>5} · kazandı %{w:4.1f} · ROI {r:+5.1f}% (eğitim {r1:+.1f} / sınama {r2:+.1f})")

    print("\n(handikap bahsinde başabaş ~%52 kazanma; ROI kapanış oranıyla, iade sayılır)")
    for ad, f in (("BÜYÜKLER", lambda x: not x["gen"]), ("HEPSİ", lambda x: True)):
        T = [x for x in S if f(x)]
        print(f"\n--- {ad} ({len(T)}) ---")
        print("TERS STRATEJİ: geçmişine göre UCUZ tarafı (kalın) oyna — sapma eşiğine göre")
        for e in (0.15, 0.25, 0.5, 0.75):
            satir(f"|sapma| ≥ {e:.2f} gol · ucuz taraf", [oyna(x, "ev" if x["sapma"] < 0 else "dep") for x in T if abs(x["sapma"]) >= e])
        print("TERS'in TERSİ: piyasanın geçmişe göre PAHALI fiyatladığı taraf (yıldızlı) — piyasa bir şey biliyor mu?")
        for e in (0.25, 0.5, 0.75):
            satir(f"|sapma| ≥ {e:.2f} gol · pahalı taraf", [oyna(x, "ev" if x["sapma"] > 0 else "dep") for x in T if abs(x["sapma"]) >= e])
        print("DÖNÜM NOKTASI + PARA: sapma ≥ 0.5 ve kapanışa kadar para da AYNI pahalı tarafa aktı (çizgi o tarafa 0.25+ kaydı)")
        satir("pahalı taraf + para aynı yön", [oyna(x, "ev" if x["sapma"] > 0 else "dep") for x in T
                                              if abs(x["sapma"]) >= 0.5 and abs(x["hareket"]) >= 0.25 and (x["hareket"] < 0) == (x["sapma"] > 0)])
        satir("ucuz taraf + para ucuz tarafa aktı", [oyna(x, "ev" if x["sapma"] < 0 else "dep") for x in T
                                                   if abs(x["sapma"]) >= 0.5 and abs(x["hareket"]) >= 0.25 and (x["hareket"] < 0) == (x["sapma"] < 0)])
        satir("ucuz taraf ama para karşıya aktı", [oyna(x, "ev" if x["sapma"] < 0 else "dep") for x in T
                                                  if abs(x["sapma"]) >= 0.5 and abs(x["hareket"]) >= 0.25 and (x["hareket"] < 0) == (x["sapma"] > 0)])
    # 09.12 kullanıcı: Strategy Creator filtreleri (arşivde verisi olanlar) — büyükler, |sapma| ≥ 0.5, ucuz taraf
    KUPA = re.compile(r"(?i)cup|kupa|pokal|copa|coupe|coppa|taça|beker|trophy|shield|super ?cup|play-?off|qualif")
    B = [x for x in S if not x["gen"] and abs(x["sapma"]) >= 0.5]
    U = lambda x: oyna(x, "ev" if x["sapma"] < 0 else "dep")
    ucuz = lambda x: "ev" if x["sapma"] < 0 else "dep"
    print(f"\n=== STRATEGY CREATOR filtreleri · büyükler · |sapma| ≥ 0.5 · ucuz taraf ({len(B)}) ===")
    print("KUPA:")
    satir("lig maçları (kupa hariç)", [U(x) for x in B if not KUPA.search(x["lig"])])
    satir("kupa maçları", [U(x) for x in B if KUPA.search(x["lig"])])
    print("ÇİZGİ (kapanış handikabı, favori ne kadar güçlü):")
    for a_, b_ in ((0, 0.25), (0.5, 0.75), (1.0, 1.5), (1.75, 9)):
        satir(f"|çizgi| {a_}–{b_}", [U(x) for x in B if a_ <= abs(x["ck"]) <= b_])
    satir("ucuz taraf FAVORİ", [U(x) for x in B if (ucuz(x) == "ev") == (x["ck"] < 0) and x["ck"] != 0])
    satir("ucuz taraf ALTTAKİ (handikap alan)", [U(x) for x in B if (ucuz(x) == "ev") == (x["ck"] > 0) and x["ck"] != 0])
    print("SEZONUN HAFTASI:")
    for a_, b_ in ((1, 5), (6, 15), (16, 30), (31, 99)):
        satir(f"hafta {a_}–{b_}", [U(x) for x in B if a_ <= x["hafta"] <= b_])
    print("DÖNÜM NOKTASI (ucuz takımın son 5 maçtaki piyasa gücü değişimi):")
    tr_u = lambda x: x["tr_ev"] if ucuz(x) == "ev" else x["tr_dep"]
    satir("ucuz takım son 5 maçta DEĞER KAYBETTİ (−0.25+) — dipten al", [U(x) for x in B if tr_u(x) <= -0.25])
    satir("ucuz takım son 5 maçta sabit", [U(x) for x in B if -0.25 < tr_u(x) < 0.25])
    satir("ucuz takım son 5 maçta DEĞER KAZANDI (+0.25)", [U(x) for x in B if tr_u(x) >= 0.25])
    # en çok sapan ligler (büyükler, ucuz taraf, sapma ≥ 0.5)
    G = defaultdict(list)
    for x in S:
        if not x["gen"] and abs(x["sapma"]) >= 0.5:
            G[x["lig"]].append(oyna(x, "ev" if x["sapma"] < 0 else "dep"))
    print("\nLİG KIRILIMI (büyükler, |sapma| ≥ 0.5, ucuz taraf, 25+ maç):")
    for lig, X in sorted(G.items(), key=lambda kv: -len(kv[1]))[:15]:
        if len(X) >= 25:
            satir(lig[:40], X)


if __name__ == "__main__":
    main()
