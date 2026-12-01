"""Bingo 75+ Pinnacle — zamanlama ölçümü (salt okuma). Ayar için:
1) 7M gecikmesi: Pinnacle'ın yeni kaydını ilk gördüğümüz an - kayıt anı (data/bingo/pin7m_gecikme.jsonl)
2) Kupon anında gecikme (Pinnacle kaydından tespite) ve iddaa bizden önce düşürmüş mü (idd_once vs iddaa)
3) Gecikme ve 'iddaa zaten düştü' kovalarına göre tutma / ROI (sanal kuponlar, iddaa oranıyla)
4) Gerçek kuponlarda sinyal oranı -> gönderilen oran farkı
Kullanım: python3 bingo_zaman.py"""
import json, os, sqlite3, statistics

KOK = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(KOK, "data", "bingo")


def yuzde(L, q):
    L = sorted(L)
    return L[min(len(L) - 1, int(q * len(L)))] if L else None


def main():
    G = []
    p = os.path.join(B, "pin7m_gecikme.jsonl")
    if os.path.exists(p):
        G = [json.loads(s)["yas"] for s in open(p).read().splitlines()[-5000:] if s.strip()]
    print(f"== 7M GECİKMESİ (yeni Pinnacle kaydını gördüğümüzde kaç sn eskiydi) n={len(G)}")
    if G:
        print(f"  medyan {statistics.median(G):.0f} sn · %25 {yuzde(G, .25):.0f} · %75 {yuzde(G, .75):.0f} · %90 {yuzde(G, .9):.0f} sn")
        for a, b in ((0, 10), (10, 20), (20, 40), (40, 90), (90, 1e9)):
            print(f"  {a:>3}-{'∞' if b > 1e8 else int(b):<3} sn: %{100 * sum(a <= g < b for g in G) / len(G):.0f}")
    c = sqlite3.connect(f"file:{os.path.join(B, 'bingo.db')}?mode=ro", uri=True)
    R = c.execute("SELECT tur, sec, iddaa, idd_once, gecikme, sonuc FROM pkupon WHERE gecikme IS NOT NULL").fetchall()
    print(f"\n== SANAL KUPON ANINDA (ölçüm başladıktan sonra) n={len(R)}")
    if R:
        g = [r[4] for r in R]
        print(f"  Pinnacle kaydından tespite: medyan {statistics.median(g):.0f} sn · %90 {yuzde(g, .9):.0f} sn")
        dus = [r for r in R if r[3] and r[3] > r[2] * 1.02]
        print(f"  iddaa bizden ÖNCE %2+ düşürmüş: {len(dus)}/{len(R)}")

        def kova(ad, L):
            Bt = [r for r in L if r[5] in ("tuttu", "yattı")]
            if not Bt:
                print(f"  {ad:34s} n {len(L):3d} · biten 0"); return
            w = sum(r[5] == "tuttu" for r in Bt); net = sum((r[2] - 1) if r[5] == "tuttu" else -1 for r in Bt)
            print(f"  {ad:34s} n {len(L):3d} · biten {len(Bt):3d} · tuttu {w:3d} (%{100 * w / len(Bt):.0f}) · ROI {100 * net / len(Bt):+.1f}%")
        print("  -- gecikmeye göre")
        for a, b in ((0, 15), (15, 30), (30, 60), (60, 1e9)):
            kova(f"{a}-{'∞' if b > 1e8 else int(b)} sn", [r for r in R if a <= r[4] < b])
        print("  -- iddaa bizden önce düşürmüş mü")
        kova("iddaa henüz düşmemiş", [r for r in R if not (r[3] and r[3] > r[2] * 1.02)])
        kova("iddaa zaten %2+ düşürmüş", dus)
        print("  -- tür")
        for t_ in ("keskin05", "keskin", "zaman"):
            kova(t_, [r for r in R if r[0] == t_])
    p = os.path.join(B, "gercek.jsonl")
    L = [json.loads(s) for s in open(p).read().splitlines() if s.strip()] if os.path.exists(p) else []
    print(f"\n== GERÇEK EMİR n={len(L)}")
    from collections import Counter
    for d, n in Counter(x.get("durum", "?").split(" (")[0] for x in L).most_common():
        print(f"  {d}: {n}")
    S = [x for x in L if x.get("durum") == "GÖNDERİLDİ" and x.get("gonderilen")]
    if S:
        f = [float(x["gonderilen"]) / float(x["oran"]) - 1 for x in S]
        print(f"  sinyal oranı -> gönderilen: medyan %{100 * statistics.median(f):+.1f} · gönderim süresi medyan {statistics.median([x['at'] - x['t'] for x in S]):.0f} sn")


if __name__ == "__main__":
    main()
