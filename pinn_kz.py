"""02.12: PİNN kâr/zarar — sekme × tür × düşüş yüzdesi (iddaa oranıyla 50 ₺ sanal kuponlar). SADECE OKUR.
Kullanım: python3 pinn_kz.py [dk] [temiz]
  dk    = dakika aralığı + "N. dk sonrası" eşikleri
  temiz = sadece iddaa oranı kaynağın adil oranının 0.6–1.3 katı olan kuponlar (donmuş/bozuk iddaa oranı ayıklanır, 02.12)
          adil oran: kuponda kayıtlı (k_adil) > düşen seçeneğin kendisiyse pin_adil > Üst+0.5 için hiz.jsonl (Pinnacle, yoksa SBOBET)"""
import json, os, sqlite3, sys
from datetime import datetime
import bingo as B
import pin_canli as PCL

TAB = (("pkupon", "Pinnacle 75+"), ("pkupon_t", "Pinnacle Tüm"), ("skupon", "SBOBET 75+"), ("skupon_t", "SBOBET Tüm"), ("karkupon", "KARAR"), ("fkupon", "FİLTRE"))
BANT = ((0.03, 0.05), (0.05, 0.07), (0.07, 0.10), (0.10, 0.15), (0.15, 9))
DK = "dk" in sys.argv[1:]
TEMIZ = "temiz" in sys.argv[1:]
HZ = {}
_hy = os.path.join(os.path.dirname(B.DB), "hiz.jsonl")
if TEMIZ and os.path.exists(_hy):
    for l in open(_hy):
        try:
            r = json.loads(l)
        except Exception:
            continue
        g = sum(map(int, r["sk"].split("-")))
        u = None
        p = r.get("p")
        if p and p.get("sk") == r["sk"] and p.get("u") and p["u"][0]:
            u = p["u"][0]
        sb = r.get("s")
        if u is None and sb and sb.get("sk") == r["sk"] and sb.get("u") and sb.get("a") and sb.get("cz") is not None:
            try:
                u = PCL._ust_adil(g + 0.5, g, PCL._lam(sb["cz"], g, sb["u"], sb["a"]))
            except Exception:
                pass
        if u:
            HZ.setdefault(int(r["x"]), []).append((r["t"], r["sk"], u))


def adil(r):
    """kuponun kendi seçeneğinin kaynak adil oranı (yoksa None)"""
    dus, io, so, tt, tur, sec, dk, k_adil, pin_adil, sinyal, xid, at, sk = r
    if k_adil:
        return k_adil
    if sec == sinyal and pin_adil:
        return pin_adil
    if tur == "keskin05" and xid in HZ:
        t0 = datetime.fromisoformat(at).timestamp()
        H = [(abs(t - t0), u) for t, s2, u in HZ[xid] if s2 == sk and abs(t - t0) <= 90]
        if H:
            return min(H)[1]
    return None
c = sqlite3.connect(f"file:{B.DB}?mode=ro", uri=True, timeout=20)


def satir(ad, R):
    n = len(R); t = sum(1 for r in R if r[2] == "tuttu")
    net = sum(r[3] * (r[1] - 1) if r[2] == "tuttu" else -r[3] for r in R)
    ort = sum(r[1] for r in R) / n
    return f"   {ad:22} {n:4} kupon · {t:3} tuttu (%{100 * t / n:3.0f}) · ort oran {ort:4.2f} · net {net:+7.0f} ₺ · ROI %{100 * net / sum(r[3] for r in R):+5.0f}"


for tab, ad in TAB:
    try:
        kol = {r[1] for r in c.execute(f"PRAGMA table_info({tab})")}
        ka = "k_adil" if "k_adil" in kol else "NULL"
        R = c.execute(f"""SELECT dusus, iddaa, sonuc, tutar, COALESCE(tur,''), sec, dk, {ka}, pin_adil, sinyal, xid, at, skor
                          FROM {tab} WHERE sonuc IN ('tuttu','yattı')""").fetchall()
        if TEMIZ:
            hepsi = len(R)
            A = [(r, adil(r)) for r in R]
            bil = sum(1 for _, a in A if a is None)
            R = [r for r, a in A if a and B.ORAN_ALT <= r[1] / a <= B.ORAN_UST]
            print(f"\n   [temiz] {ad}: {hepsi} kupondan {len(R)} kaldı · bozuk/donmuş oran {hepsi - len(R) - bil} · adil oran bilinmiyor (çıkarıldı) {bil}")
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
