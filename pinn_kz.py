"""02.12: PİNN kâr/zarar — sekme × tür × düşüş yüzdesi (iddaa oranıyla 50 ₺ sanal kuponlar). SADECE OKUR.
Kullanım: python3 pinn_kz.py   ·   python3 pinn_kz.py dk  (dakika aralığı + "N. dk sonrası" eşikleri)"""
import sqlite3, sys
import bingo as B

TAB = (("pkupon", "Pinnacle 75+"), ("pkupon_t", "Pinnacle Tüm"), ("skupon", "SBOBET 75+"), ("skupon_t", "SBOBET Tüm"), ("karkupon", "KARAR"), ("fkupon", "FİLTRE"))
BANT = ((0.03, 0.05), (0.05, 0.07), (0.07, 0.10), (0.10, 0.15), (0.15, 9))
DK = len(sys.argv) > 1 and sys.argv[1] == "dk"
c = sqlite3.connect(f"file:{B.DB}?mode=ro", uri=True, timeout=20)


def satir(ad, R):
    n = len(R); t = sum(1 for r in R if r[2] == "tuttu")
    net = sum(r[3] * (r[1] - 1) if r[2] == "tuttu" else -r[3] for r in R)
    ort = sum(r[1] for r in R) / n
    return f"   {ad:22} {n:4} kupon · {t:3} tuttu (%{100 * t / n:3.0f}) · ort oran {ort:4.2f} · net {net:+7.0f} ₺ · ROI %{100 * net / sum(r[3] for r in R):+5.0f}"


for tab, ad in TAB:
    try:
        R = c.execute(f"SELECT dusus, iddaa, sonuc, tutar, COALESCE(tur,''), sec, dk FROM {tab} WHERE sonuc IN ('tuttu','yattı')").fetchall()
    except Exception as e:
        print(f"\n== {ad}: okunamadı ({e})"); continue
    acik = c.execute(f"SELECT COUNT(*) FROM {tab} WHERE sonuc IS NULL").fetchone()[0]
    print(f"\n== {ad} · biten {len(R)} · açık {acik}")
    if not R:
        continue
    print(satir("TOPLAM", R))
    for tur in ("keskin05", "keskin", "zaman"):
        T = [r for r in R if r[4] == tur]
        if not T:
            continue
        print(satir({"keskin05": "⚡ keskin → Üst+0.5", "keskin": "⚡ keskin (düşen)", "zaman": "⏳ zaman"}[tur], T))
        if DK:
            for a, b in ((0, 16), (16, 31), (31, 46), (46, 61), (61, 76), (76, 200)):
                K = [r for r in T if r[6] is not None and a <= r[6] < b]
                if K:
                    print(satir(f"   dk {a}–{b - 1 if b < 200 else '90+'}", K))
            for e in (30, 45, 60, 70, 75, 80, 85):
                K = [r for r in T if r[6] is not None and r[6] >= e]
                if K:
                    print(satir(f"   ≥ {e}. dk", K))
            continue
        for a, b in BANT:
            K = [r for r in T if r[0] is not None and a <= r[0] < b]
            if K:
                print(satir(f"   düşüş %{100*a:.0f}–{'+' if b > 1 else f'{100*b:.0f}'}", K))
