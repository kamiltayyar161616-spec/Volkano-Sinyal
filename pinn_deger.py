"""PİNN keskin sinyaller × iddaa DEĞER bandı (salt okuma).
değer = iddaa oranı / Pinnacle adil oranı (Pinnacle düştükten SONRAKİ adil). 1'in üstü: iddaa Pinnacle'ın yeni fiyatına henüz gelmemiş (geride).
Her sinyal için iki sonuç (çift kontrol):
  SEÇENEK  = düşen seçeneğin kendisi iddaa oranıyla
  GOL      = mevcut skorun Üst +0.5'i (sinyalden sonra en az 1 gol geldi mi) — oran yok, tutma oranı
Ayrıca: iddaa bizden önce düşürmüş mü (sanal kuponlardaki idd_once), Pinnacle düşüş büyüklüğü × değer, dakika × değer.
Kullanım: python3 pinn_deger.py"""
import os, re, sqlite3
from collections import defaultdict

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bingo", "bingo.db")


def kes(sec, sk):
    if sec.startswith("Üst"):
        return True
    if sec.startswith("Alt"):
        return False
    a, x = map(int, sk.split("-")); k = sec[3:]
    return k in ("1", "2") if a == x else k != ("1" if a > x else "2")


def gol_geldi(sk, fi):
    try:
        a, b = map(int, sk.split("-"))
        m = re.match(r"\s*(\d+)-(\d+)", fi or "")
        return int(m.group(1)) + int(m.group(2)) > a + b
    except Exception:
        return None


def db_(v):
    return "<0.80" if v < .8 else "0.80-0.90" if v < .9 else "0.90-1.00" if v < 1 else "1.00-1.10" if v < 1.1 else "1.10+"


def main():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    R = []
    for tab, ad in (("psinyal", "75+"), ("psinyal_t", "tüm")):
        try:
            for at, ev, dk, sk, sec, io, de, so, fi, du in c.execute(
                    f"select at,ev,dk,skor,sec,iddaa,deger,sonuc,final,dusus from {tab} where sonuc in ('tuttu','yattı') and iddaa>=1.2 and deger is not null"):
                if kes(sec, sk):
                    R.append(dict(tab=ad, at=at, ev=ev, dk=dk, sk=sk, sec=sec, io=io, de=de, w=so == "tuttu", g=gol_geldi(sk, fi), du=du))
        except sqlite3.OperationalError:
            pass
    seen, T = set(), []
    for r in sorted(R, key=lambda r: r["tab"] != "75+"):      # 75+ ve tüm maç aynı sinyali iki kez saymasın
        k = (r["ev"], r["sk"], r["sec"])
        if k not in seen:
            seen.add(k); T.append(r)
    print(f"KESKİN SİNYAL (sonuçlanmış, iddaa ≥1.20): {len(T)}  [75+ {sum(r['tab']=='75+' for r in T)} · tüm maç {sum(r['tab']=='tüm' for r in T)}]")

    def satir(L):
        n = len(L)
        w = sum(r["w"] for r in L); net = sum((r["io"] - 1) if r["w"] else -1 for r in L)
        G = [r for r in L if r["g"] is not None]; gw = sum(r["g"] for r in G)
        return f"n{n:3d} | SEÇENEK {w:2d} tuttu %{100*w/n:3.0f} ROI {100*net/n:+6.1f}% | GOL geldi {gw}/{len(G)}" + (f" %{100*gw/len(G):.0f}" if G else "")

    def tablo(baslik, anahtar, sira=None):
        G = defaultdict(list)
        for r in T:
            G[anahtar(r)].append(r)
        print(f"\n== {baslik}")
        for k in (sira or sorted(G)):
            if G.get(k):
                print(f"  {str(k):22s} {satir(G[k])}")

    tablo("iddaa DEĞER bandı", lambda r: db_(r["de"]), ["<0.80", "0.80-0.90", "0.90-1.00", "1.00-1.10", "1.10+"])
    tablo("DEĞER × pazar", lambda r: (db_(r["de"]), "Üst" if r["sec"].startswith("Üst") else "MS"))
    tablo("DEĞER × dakika", lambda r: (db_(r["de"]), "0-45" if r["dk"] < 46 else "46-74" if r["dk"] < 75 else "75+"))
    tablo("DEĞER × Pinnacle düşüşü", lambda r: (db_(r["de"]), "%3-5" if r["du"] < .05 else "%5-8" if r["du"] < .08 else "%8+"))
    # iddaa bizden önce düşürmüş mü (sadece kupon tablolarında ölçülüyor)
    K = []
    for tab in ("pkupon", "pkupon_t"):
        try:
            K += c.execute(f"select ev,skor,sec,iddaa,idd_once,sonuc,tur from {tab} where sonuc in ('tuttu','yattı') and idd_once is not null").fetchall()
        except sqlite3.OperationalError:
            pass
    print(f"\n== iddaa DA hareket etti mi (sanal kupon, n={len(K)})")
    for ad, f in (("iddaa yerinde (≤%2 düşüş)", lambda k: k[4] <= k[3] * 1.02), ("iddaa da düşürdü (>%2)", lambda k: k[4] > k[3] * 1.02)):
        L = [k for k in K if f(k)]
        if L:
            w = sum(k[5] == "tuttu" for k in L); net = sum((k[3] - 1) if k[5] == "tuttu" else -1 for k in L)
            print(f"  {ad:28s} n{len(L):3d} tuttu {w:2d} %{100*w/len(L):3.0f} ROI {100*net/len(L):+6.1f}%")
    print("\n== TEK TEK (değer sırasıyla)")
    for r in sorted(T, key=lambda r: -r["de"]):
        print(f"  değer {r['de']:.2f} · {r['tab']:3s} {r['dk']:2d}' {r['sk']:4s} {r['sec']:8s} @{r['io']:<5} -%{100*r['du']:.0f} · {'✓' if r['w'] else '✗'} seçenek · {'gol ✓' if r['g'] else 'gol ✗' if r['g'] is not None else ''} · {r['ev'][:24]}")


if __name__ == "__main__":
    main()
