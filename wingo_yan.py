"""Wingo yan bahisler (Volkano oranları 24.12) — SADECE OKUR. Her bahis için: teorik geri dönüş, verideki gerçek sıklık,
öğrenmede (ilk %70) EN İYİ seçenek testte (son %30) tutuyor mu. Vergi %12 kazancın kârından."""
import re, subprocess
from collections import Counter
U = re.search(r"postgresql://[^\"' \n]+", open("/root/wingo-oracle/.env").read()).group(0)
out = subprocess.run(["psql", U, "-At", "-P", "pager=off", "-c", "SELECT all_numbers FROM draws WHERE all_numbers IS NOT NULL ORDER BY id"], capture_output=True, text=True).stdout
D = [[int(x) for x in l.split(",")] for l in out.splitlines() if l.count(",") == 34]
n0 = int(len(D) * .7); TR, TE = D[:n0], D[n0:]
net = lambda o: 1 + (o - 1) * 0.88
print(f"çekiliş {len(D)} · test {len(TE)}\n")


def bahis(ad, oran, secenekler, tuttu):
    """secenekler: olası seçimler; tuttu(sec, n) -> bool"""
    tr = {s: sum(tuttu(s, n) for n in TR) / len(TR) for s in secenekler}
    en = max(tr, key=tr.get)
    te = sum(tuttu(en, n) for n in TE) / len(TE)
    gen = {s: sum(tuttu(s, n) for n in D) / len(D) for s in secenekler}
    ort = sum(gen.values()) / len(gen)
    gerek = 1 / net(oran)
    print(f"== {ad} @{oran} — vergi sonrası başabaş için %{100*gerek:.2f} lazım")
    print(f"   ortalama seçenek %{100*ort:.2f} -> geri dönüş brüt %{100*ort*oran:.1f} / net %{100*ort*net(oran):.1f}")
    print(f"   öğrenmede en iyi: {en} (%{100*tr[en]:.2f}) -> TESTTE %{100*te:.2f} -> net geri dönüş %{100*te*net(oran):.1f}  {'<<< ARTIDA' if te > gerek else ''}")
    ilk = sorted(gen, key=gen.get, reverse=True)[:5]
    print(f"   tüm veride en sık 5: {[(s, round(100*gen[s], 2)) for s in ilk]}\n")


bahis("Son top Alt 24.5", 1.80, ["Alt", "Üst"], lambda s, n: (n[34] <= 24) == (s == "Alt"))
bahis("İlk 5 içinde sayı", 8.00, range(1, 49), lambda s, n: s in n[:5])
bahis("İlk çekilen sayı", 45.00, range(1, 49), lambda s, n: n[0] == s)
bahis("Son çekilen sayı (35.)", 45.00, range(1, 49), lambda s, n: n[34] == s)
bahis("İlk ya da son sayı", 22.00, range(1, 49), lambda s, n: s in (n[0], n[34]))
