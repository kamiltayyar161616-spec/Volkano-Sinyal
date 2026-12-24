"""iddaa İY/MS + Doğru Skor oranları — ne işe yarar? SADECE OKUR.
Kaynaklar: data/iyms_kars/kars.db (iddaa İY/MS ilk / son / son 5 dk), data/skor/skor.db (iddaa doğru skor ilk / 3 sa / son),
sonuçlar data/iddaa_skor.db (iy_ev, iy_dep, ev, dep). ROI iddaa SON oranıyla (vergi yok).
Bakılanlar: (1) kalibrasyon — oran bandına göre gerçek tutma vs iddaa'nın marjsız ihtimali, (2) para hareketi — ilk -> son düşen/yükselen
seçenekler, (3) maçta en çok para giren seçenek(ler)."""
import json, sqlite3
from collections import defaultdict
K = "/root/Volkano-Sinyal/data/"
S = sqlite3.connect(f"file:{K}iddaa_skor.db?mode=ro", uri=True)
SON = {i: (ie, idp, e, d) for i, ie, idp, e, d in S.execute("SELECT iid, iy_ev, iy_dep, ev, dep FROM s WHERE ev IS NOT NULL AND iy_ev IS NOT NULL")}
print("sonuçlu maç (iddaa_skor):", len(SON))


def oku(x):
    if not x:
        return {}
    try:
        d = json.loads(x) if isinstance(x, str) else x
    except Exception:
        return {}
    if isinstance(d, dict):
        o = {}
        for k, v in d.items():
            if isinstance(v, dict):
                v = v.get("o") or v.get("odd") or v.get("oran")
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            if v > 1:
                o[str(k)] = v
        return o
    return {}


def iy_ad(h, a):
    return "1" if h > a else "2" if a > h else "0"


def norm_iyms(k):
    k = k.replace("X", "0").replace("x", "0").replace(" ", "")
    return k if len(k) == 3 and k[1] == "/" else None


def norm_skor(k):
    k = k.replace(":", "-").replace(" ", "")
    return k if "-" in k and all(p.isdigit() for p in k.split("-")) else None


def bant(o):
    for a, b in ((1, 2), (2, 3.5), (3.5, 6), (6, 10), (10, 20), (20, 40), (40, 1e9)):
        if a <= o < b:
            return f"{a:g}-{b:g}" if b < 1e9 else f"{a:g}+"


def analiz(ad, R, sonuc, norm):
    """R: [(iid, ilk{}, son{})]"""
    print(f"\n################ {ad} · maç {len(R)} ################")
    print("örnek seçenekler:", list(R[0][2].items())[:8] if R else None)
    KAL, HAR, TOP = defaultdict(list), defaultdict(list), defaultdict(list)
    n_mac = 0
    for iid, ilk, son in R:
        g = sonuc(iid)
        if g is None:
            continue
        S_ = {norm(k): v for k, v in son.items() if norm(k)}
        I_ = {norm(k): v for k, v in ilk.items() if norm(k)}
        if len(S_) < 5:
            continue
        n_mac += 1
        top = sum(1 / v for v in S_.values())
        for k, v in S_.items():
            w = k == g
            r = (w, (v - 1) if w else -1, (1 / v) / top, v)
            KAL[bant(v)].append(r)
            if k in I_:
                ch = v / I_[k] - 1
                hb = "a düştü %20+" if ch <= -.20 else "b düştü %10-20" if ch <= -.10 else "c düştü %3-10" if ch <= -.03 else "e yükseldi %10+" if ch >= .10 else "d sabit ±%3-10" if abs(ch) < .10 else "?"
                HAR[(hb, "fav" if v < 6 else "orta" if v < 15 else "uzak")].append(r)
        ch = sorted(((v / I_[k] - 1, k, v) for k, v in S_.items() if k in I_), key=lambda x: x[0])
        if ch:
            for j, (c_, k, v) in enumerate(ch[:3]):
                w = k == g
                TOP[f"para giren #{j+1}"].append((w, (v - 1) if w else -1, None, v))
            w3 = any(k == g for _, k, _ in ch[:3])
            TOP["para giren ilk 3'ten biri"].append((w3, None, None, None))
            k, v = ch[-1][1], ch[-1][2]
            TOP["en çok para çıkan"].append((k == g, (v - 1) if k == g else -1, None, v))
        fav = min(S_.items(), key=lambda x: x[1])
        TOP["en düşük oranlı (favori)"].append((fav[0] == g, (fav[1] - 1) if fav[0] == g else -1, None, fav[1]))
    print(f"değerlendirilen maç: {n_mac}")

    def yaz(baslik, G, sirala=None):
        print(f"\n== {baslik} ==\n{'grup':<30}{'n':>6}{'tuttu':>8}{'iddaa ihtimali':>15}{'ort oran':>9}{'ROI':>7}")
        for k in sorted(G, key=sirala or str):
            L = G[k]
            if len(L) < 20:
                continue
            w = sum(x[0] for x in L)
            pr = [x[2] for x in L if x[2] is not None]; ro = [x[1] for x in L if x[1] is not None]; od = [x[3] for x in L if x[3]]
            print(f"{str(k):<30}{len(L):>6}{100*w/len(L):>7.1f}%{(100*sum(pr)/len(pr)) if pr else 0:>14.1f}%{(sum(od)/len(od)) if od else 0:>9.2f}{(100*sum(ro)/len(ro)) if ro else 0:>+6.0f}%")
    yaz("KALİBRASYON (son oran bandı) — tuttu > ihtimal ise iddaa o bantta ucuz", KAL, sirala=lambda k: float(k.split("-")[0].rstrip("+")))
    yaz("PARA HAREKETİ (ilk -> son) × oran tipi", HAR)
    yaz("MAÇ BAŞINA SEÇİM", TOP)
    S2 = defaultdict(list)
    for iid, ilk, son in R:
        g = sonuc(iid)
        if g is None:
            continue
        for k, v in son.items():
            kk = norm(k)
            if kk:
                S2[kk].append((kk == g, (v - 1) if kk == g else -1, None, v))
    print("\n== SEÇENEK BAZINDA (en az 20) — en iyi ve en kötü ROI ==")
    L = sorted(((sum(x[1] for x in v) / len(v), k, len(v), 100 * sum(x[0] for x in v) / len(v), sum(x[3] for x in v) / len(v)) for k, v in S2.items() if len(v) >= 20), reverse=True)
    for x in L[:6] + [None] + L[-4:]:
        if x is None:
            print("   ..."); continue
        roi, k, n, t, od = x
        print(f"  {k:<8} n {n:>5} · tuttu {t:5.1f}% · ort oran {od:6.2f} · ROI {100*roi:+.0f}%")


c = sqlite3.connect(f"file:{K}iyms_kars/kars.db?mode=ro", uri=True)
kk = [r[1] for r in c.execute("PRAGMA table_info(k)")]
print("kars kolon:", kk)
R = [(i, oku(a), oku(b or s5)) for i, a, b, s5 in c.execute("SELECT i, idd_ilk, idd_son5, idd_son FROM k")]
analiz("İDDAA İY/MS (ilk -> son 5 dk)", [r for r in R if r[2]], lambda i: (lambda g: f"{iy_ad(g[0], g[1])}/{iy_ad(g[2], g[3])}" if g else None)(SON.get(i)), norm_iyms)

# VOLKANO İY/MS × iddaa marjsız ihtimal: iddaa kalibre ise (tuttu ≈ ihtimal), Volkano oranı iddaa adilinin üstündeyse değer var mı?
print("\n################ VOLKANO İY/MS vs iddaa adil (son 5 dk) ################")
V = defaultdict(list)
for i, a5, s_, v5, vs in c.execute("SELECT i, idd_son5, idd_son, vk_son5, vk_son FROM k"):
    g = SON.get(i)
    I_ = {norm_iyms(k): v for k, v in oku(a5 or s_).items() if norm_iyms(k)}
    Vk = {norm_iyms(k): v for k, v in oku(v5 or vs).items() if norm_iyms(k)}
    if not g or len(I_) < 9 or len(Vk) < 5:
        continue
    gs = f"{iy_ad(g[0], g[1])}/{iy_ad(g[2], g[3])}"
    top = sum(1 / v for v in I_.values())
    for k, vo in Vk.items():
        if k not in I_:
            continue
        p_ = (1 / I_[k]) / top
        d = vo * p_
        w = k == gs
        b_ = "a <0.90" if d < .90 else "b 0.90-1.00" if d < 1 else "c 1.00-1.10" if d < 1.10 else "d 1.10-1.25" if d < 1.25 else "e 1.25+"
        for grp in (b_, (b_, "fav <6" if vo < 6 else "6-15" if vo < 15 else "15+")):
            V[grp].append((w, (vo - 1) if w else -1, p_, vo))
print(f"{'değer (VK oran × iddaa ihtimal)':<34}{'n':>6}{'tuttu':>8}{'iddaa ihtimali':>15}{'ort VK':>8}{'ROI brüt':>9}")
for k in sorted(V, key=str):
    L = V[k]
    if len(L) < 20:
        continue
    print(f"{str(k):<34}{len(L):>6}{100*sum(x[0] for x in L)/len(L):>7.1f}%{100*sum(x[2] for x in L)/len(L):>14.1f}%{sum(x[3] for x in L)/len(L):>8.2f}{100*sum(x[1] for x in L)/len(L):>+8.0f}%")
print("(ROI brüt — Volkano vergisi %12 sadece toplam kârdan düşülür)")

c = sqlite3.connect(f"file:{K}skor/skor.db?mode=ro", uri=True)
R = [(i, oku(a), oku(b)) for i, a, b in c.execute("SELECT i, o_ilk, o_son FROM k")]
analiz("İDDAA DOĞRU SKOR (ilk -> son)", [r for r in R if r[2]], lambda i: (lambda g: f"{g[2]}-{g[3]}" if g else None)(SON.get(i)), norm_skor)
