"""SADECE OKUR. Canlı basket uzlaşısındaki 'bürolar' gerçekten canlı mı, yoksa maç öncesinde donmuş çizgi mi?  python3 /root/uz_donuk.py"""
import os, sqlite3
from statistics import mean, median
K = os.environ.get("SAHA_DATA", "/root/Volkano-Sinyal/data")
ac = lambda f: sqlite3.connect(f"file:{K}/{f}?mode=ro", uri=True)
S = ac("iddaa_uzlasi_basket3.db").execute("SELECT mac, ko, taraf, cizgi, m_idd, m_uz, fark, kaynak, h, a, se, sd FROM s ORDER BY t").fetchall()
ON = {}
for mac, ko, uz, idd in ac("on_basket.db").execute("SELECT mac, ko, m_uz, m_idd FROM snap WHERE m_uz IS NOT NULL ORDER BY t"):
    ON[(mac, (ko or 0) // 21600)] = (uz, idd)                      # en son maç öncesi kayıt
R = []
for mac, ko, taraf, L, idd, uz, fark, kay, h, a, se, sd in S:
    P = {}
    for p in (kay or "").split(", "):
        ad, _, v = p.rpartition(" ")
        try:
            P[ad] = float(v)
        except ValueError:
            pass
    fs = [v for k, v in P.items() if k not in ("1xBet", "Volkano")]
    R.append(dict(mac=mac, idd=idd, xb=P.get("1xBet"), vk=P.get("Volkano"), fs=median(fs) if len(fs) >= 3 else None, on=(ON.get((mac, (ko or 0) // 21600)) or (None,))[0],
                  son=h + a if h is not None and a is not None else None, sk=(se or 0) + (sd or 0), fark=fark))
print(f"sinyal {len(R)} · 3+ Flashscore bürolu {sum(1 for r in R if r['fs'])} · maç öncesi kaydı bulunan {sum(1 for r in R if r['on'])}\n")


def fk(ad, x, y):
    D = [abs(r[x] - r[y]) for r in R if r[x] is not None and r[y] is not None]
    print(f"  {ad:46} {len(D):4} sinyal · ortalama {mean(D):4.1f} sayı · 1 sayıdan yakın %{100*sum(d <= 1 for d in D)/len(D):.0f}" if D else f"  {ad:46} veri yok")


print("== ÇİZGİLER ARASI FARK (sinyal anında)")
fk("Flashscore büroları  <->  MAÇ ÖNCESİ çizgi", "fs", "on"); fk("Flashscore büroları  <->  1xBet canlı", "fs", "xb"); fk("iddaa canlı  <->  1xBet canlı", "idd", "xb")
fk("iddaa canlı  <->  MAÇ ÖNCESİ çizgi", "idd", "on"); fk("Volkano  <->  1xBet canlı", "vk", "xb"); fk("Volkano  <->  iddaa canlı", "vk", "idd"); fk("Volkano  <->  MAÇ ÖNCESİ çizgi", "vk", "on")
print("\n== SONUCA YAKINLIK (ortalama yanılma, aynı maçlar: hepsinde çizgi var)")
Y = [r for r in R if r["son"] and all(r[k] is not None for k in ("idd", "xb", "vk"))]
if Y:
    print(f"  {len(Y)} sinyal · iddaa {mean(abs(r['idd']-r['son']) for r in Y):.1f} · 1xBet {mean(abs(r['xb']-r['son']) for r in Y):.1f} · Volkano {mean(abs(r['vk']-r['son']) for r in Y):.1f}")
print("\n== VOLKANO, 1xBet ve iddaa'nın İKİSİNDEN de ayrı düşünce onların yönü tutuyor mu (Volkano çizgisine göre, oransız)")
for lo, hi in ((2, 4), (4, 6), (6, 99)):
    w = n = 0
    for r in R:
        if r["son"] is None or None in (r["vk"], r["xb"], r["idd"]):
            continue
        d1, d2 = r["xb"] - r["vk"], r["idd"] - r["vk"]
        if d1 * d2 > 0 and lo <= min(abs(d1), abs(d2)) < hi and r["son"] != r["vk"]:
            n += 1; w += (r["son"] > r["vk"]) == (d1 > 0)
    print(f"  fark {lo}{'-' + str(hi) if hi < 99 else '+'} sayı: {n} sinyal · tuttu {w}" + (f" (%{100*w/n:.0f})" if n else ""))
print("\nson 12 sinyal: maç · skor · iddaa / 1xBet / Volkano / Flashscore / maç öncesi / biten")
for r in R[-12:]:
    print("  ", r["mac"][:32].ljust(32), r["sk"], "|", " / ".join("-" if r[k] is None else f"{r[k]:g}" for k in ("idd", "xb", "vk", "fs", "on", "son")))
