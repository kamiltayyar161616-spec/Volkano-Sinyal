"""YAMA39 (30.12 kullanıcı: "botu kapatmıyoruz, olması gereken oranlara göre oynasın"): +1.5 Üst alt oranları YENİDEN hesaplanır.
Eski tabloda sinyalden hemen sonra gelen (Volkano'nun kabul etmediği) goller de 'tuttu' sayılıyordu -> alt oranlar fazla düşüktü.
Yeni: ilk 90 sn'de gol gelen sinyaller ÇIKARILIR; p = kalanlarda sinyalden sonra en az 2 gol oranı.
Alt oran = 1 + (1.10/p − 1)/0.88  (%12 vergiden sonra %10 kâr). Oynanabilir örneği 25'ten az olan bant OYNAMAZ. 75' sonrası ve güç 1 yine kapalı.
Kayıtlı Volkano oranı bu hesapta HİÇ kullanılmaz (bir kısmı bayattı).
  python3 yama39.py        -> sadece tabloyu gösterir, hiçbir şeyi değiştirmez
  python3 yama39.py kur    -> vk_canli.py'ye yazar"""
import re, sqlite3, sys
from collections import defaultdict
from bisect import bisect_right
K, VK, SN, MIN_N = "/root/Volkano-Sinyal/data/", "/root/Volkano-Sinyal/vk_canli.py", 90, 25
for a in sys.argv[1:]:
    if a.startswith("k="): K = a[2:]
    if a.startswith("vk="): VK = a[3:]
B = ((31, "0-30"), (46, "31-45"), (61, "46-60"), (76, "61-75"))
bant = lambda dk: next((b for b, _ in B if dk < b), None)
G = defaultdict(lambda: [0, 0, 0])          # (grup, bant) -> [tüm, oynanabilir, oynanabilir +2 gol]


def ekle(g, dk, gol_sn, fark):
    b = bant(dk or 0)
    if not b: return
    x = G[(g, b)]; x[0] += 1
    if gol_sn is not None and gol_sn <= SN: return
    x[1] += 1; x[2] += fark >= 2


s = sqlite3.connect(f"file:{K}iddaa_sinyal.db?mode=ro", uri=True)
for dk, g1, g2, h, a, gs in s.execute("SELECT dk, g1, g2, h, a, gol_sn FROM s WHERE tip='ana' AND h IS NOT NULL"):
    ekle("iddaa", dk, gs, h + a - g1 - g2)
u = sqlite3.connect(f"file:{K}ucuz_bot.db?mode=ro", uri=True)
M, SK = defaultdict(list), defaultdict(list)
for t, iid, dk, g1, g2, h, a in u.execute("SELECT t, iid, dk, g1, g2, h, a FROM iz WHERE h IS NOT NULL"):
    M[(iid, g1, g2)].append((t, dk or 0, h, a))
IID = {k[0] for k in M}
for iid, t, g1, g2 in u.execute("SELECT iid, t, g1, g2 FROM skor ORDER BY iid, t"):
    if iid in IID: SK[iid].append((t, g1 + g2))
for (iid, g1, g2), X in M.items():
    X.sort(); t0, dk, h, a = X[0]; n = sum(1 for x in X if x[0] - t0 <= 120)
    if n < 2: continue
    L = SK.get(iid, []); i = bisect_right([z[0] for z in L], t0)
    ilk = next((t - t0 for t, g in L[i:] if g > g1 + g2), None)
    ekle("3" if n >= 3 else "2", dk, ilk, h + a - g1 - g2)
T = {}
AD = {"iddaa": "iddaa sinyal", "2": "ucuz güç 2", "3": "ucuz güç 3+"}
print(f"{'grup':13} {'dk':6} {'tüm':>5} {'oynanabilir':>11} {'+2 gol':>7}  yeni alt oran")
for g in ("iddaa", "2", "3"):
    R = []
    for b, ad in B:
        n, o, w = G[(g, b)]
        p = w / o if o else 0
        alt = round(1 + (1.10 / p - 1) / .88 + .0049, 2) if o >= MIN_N and p > 0 else None
        R.append((b, alt, round(p, 2) if alt else None))
        print(f"{AD[g]:13} {ad:6} {n:5} {o:11} {100*p:6.0f}%  {alt if alt else 'OYNAMAZ (örnek az)'}")
    T[g] = tuple(R)
if "kur" not in sys.argv: print("\nSadece gösterildi, bot değişmedi."); sys.exit(0)
src = open(VK).read()
if "YAMA39" in src: print("zaten uygulanmış"); sys.exit(0)
m = re.search(r"^G2_TABLO = \{.*?^(?=\n\ndef _g2_ayar)", src, re.S | re.M)
assert m, "G2_TABLO bulunamadı"
src = src[:m.start()] + "G2_TABLO = " + repr(T) + "   # YAMA39: oynanabilir sinyallerden\n" + src[m.end():]
src = src.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA39: alt oranlar oynanabilir sinyallerden]', 1)
open(VK, "w").write(src); print("YAMA39 OK")
