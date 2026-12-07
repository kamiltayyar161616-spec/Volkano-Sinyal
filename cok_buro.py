"""07.12 kullanıcı: bir canlı maçta 7M'deki BÜTÜN bürolarının son canlı oranları -> marjsız ortalama (piyasa uzlaşısı)
-> 1xBet canlı oranlarıyla karşılaştır; 1xBet'in uzlaşıdan fazla verdiği (değerli) bahisleri göster. Sadece okur.
MS 1/X/2 + Çifte Şans: her büronun marjsız 1X2 olasılığı, büroların ortalaması.
Alt/Üst: her büronun ana çizgi + Üst/Alt oranından kalan gol beklentisi (λ) çözülür, λ'ların ortalamasıyla 1xBet'in her çizgisi için adil oran.
  python3 cok_buro.py <takım adı parçası>      örn: python3 cok_buro.py Qarabag"""
import re
import sys
import time
from datetime import datetime, timezone
from statistics import mean, median

import m7
import pin_canli as PC
import pin_xb as X

HDA = "https://odds.7m.com.cn/DataByLive2/{}_hda.js?f={}"
OU = "https://odds.7m.com.cn/DataByLive2/{}_ou.js?f={}"
TAZE = 600          # büronun son canlı kaydı en fazla 10 dk eski
ESIK = 0.0


def bul_7m(q):
    P = m7.program()
    c = m7._db()
    try:
        for i, x in P.items():
            if x["durum"] not in (1, 2, 3):
                continue
            try:
                ta, tb, mn = m7.ad(i, c)
            except Exception:
                continue
            if q.lower() in (ta + " " + tb).lower():
                return i, ta, tb, mn, x
    finally:
        c.close()
    return None


def son_noktalar(url, mid, alanlar, skor):
    """her büronun skoru şu anki skorla aynı, en taze canlı kaydı: {büro: (yaş_sn, *alanlar)}"""
    import pin7m_canli as P7                              # bot ile aynı oturum (Referer 7msport, önbelleksiz ?f=)
    b = P7._get(url.format(mid, int(time.time() * 1000)))
    out = {}
    simdi = datetime.now(timezone.utc)
    for blk in re.split(r"p\['\d+'\]\s*=\s*", b)[1:]:
        nm = re.search(r"'name':'([^']*)'", blk)
        if not nm:
            continue
        en = None
        for e in re.findall(r"\{([^{}]*'dt':[^{}]*)\}", blk):
            g = dict(re.findall(r"'(\w+)':'([^']*)'", e))
            sk = re.findall(r"\d+", g.get("score", ""))
            t = m7.t8(g.get("dt"))
            if not t or len(sk) < 2 or (int(sk[0]), int(sk[1])) != skor:
                continue
            try:
                p = tuple(float(g[k]) for k in alanlar)
            except (KeyError, ValueError):
                continue
            if en is None or t > en[0]:
                en = (t, *p)
        if en and (simdi - en[0]).total_seconds() <= TAZE:
            out[nm.group(1)] = ((simdi - en[0]).total_seconds(), *en[1:])
    return out


def main(q):
    m = bul_7m(q)
    if not m:
        print("7M canlı programında bulunamadı:", q)
        return
    i, ta, tb, mn, x = m
    skor = (x["ev"], x["dep"]); gol = sum(skor)
    print(f"7M {i} | {ta} - {tb} | {mn} | {m7.dakika(x)}' skor {skor[0]}-{skor[1]}")
    H = son_noktalar(HDA, i, ("p1", "p2", "p3"), skor)
    O = son_noktalar(OU, i, ("p3", "p1", "p2"), skor)
    # MS uzlaşısı
    PR = []
    for b, (yas, o1, ox, o2) in H.items():
        if min(o1, ox, o2) <= 1:
            continue
        t = 1 / o1 + 1 / ox + 1 / o2
        PR.append((1 / o1 / t, 1 / ox / t, 1 / o2 / t))
    LM = []
    for b, (yas, cz, ust, alt) in O.items():
        if ust > 1 and alt > 1:
            try:
                LM.append(PC._lam(cz, gol, ust, alt))
            except Exception:
                pass
    print(f"büro sayısı: 1X2 {len(PR)} · Alt/Üst {len(LM)}"
          + (f" · ana çizgiler {sorted({round(v[1], 2) for v in O.values()})}" if O else ""))
    if not PR and not LM:
        print("7M'de bu skorla taze canlı oran yok"); return
    F = {}
    if PR:
        p1, px, p2 = (mean(z[k] for z in PR) for k in range(3))
        F.update({"MS 1": p1, "MS X": px, "MS 2": p2, "ÇŞ 1X": p1 + px, "ÇŞ 12": p1 + p2, "ÇŞ X2": px + p2})
    lam = median(LM) if LM else None
    if lam:
        print(f"kalan gol beklentisi (λ) ortanca {lam:.2f} · bürolar arası {min(LM):.2f}–{max(LM):.2f}")
    # 1xBet
    xl = X.xb_canli()
    en = None
    for g in xl:
        s1, s2 = X._benz(ta, g["ev"]), X._benz(tb, g["dep"])
        if s1 >= 0.5 and s2 >= 0.5 and s1 + s2 >= 1.3 and (en is None or s1 + s2 > en[0]):
            en = (s1 + s2, g)
    if not en:
        print("1xBet canlıda eşleşmedi"); return
    G = X._xb(f"/GetGameZip?id={en[1]['I']}&lng=en&isSubGames=true&GroupEvents=true&countevents=400&grMode=4&partner=1&topGroups=&marketType=1").get("Value") or {}
    fs = (G.get("SC") or {}).get("FS") or {}
    xsk = (int(fs.get("S1") or 0), int(fs.get("S2") or 0))
    print(f"1xBet: {en[1]['ev']} - {en[1]['dep']} skor {xsk[0]}-{xsk[1]}" + ("" if xsk == skor else "  ⚠ SKOR FARKLI — karşılaştırma geçersiz olabilir"))
    XB = {}
    for ge in G.get("GE") or []:
        for a in ge.get("E") or []:
            for o in a:
                c, t, gr = o.get("C"), o.get("T"), ge.get("G")
                if not c:
                    continue
                if gr == 1 and t in (1, 2, 3):
                    XB[{1: "MS 1", 2: "MS X", 3: "MS 2"}[t]] = c
                elif gr == 8 and t in (4, 5, 6):
                    XB[{4: "ÇŞ 1X", 5: "ÇŞ 12", 6: "ÇŞ X2"}[t]] = c
                elif gr == 17 and t in (9, 10) and o.get("P") is not None:
                    XB[(float(o["P"]), "Üst" if t == 9 else "Alt")] = c
    S = []
    for k, o in XB.items():
        if isinstance(k, str):
            p = F.get(k)
            if not p:
                continue
            adil = 1 / p; ad = k
        else:
            if not lam:
                continue
            L, yon = k
            if L <= gol:
                continue
            try:
                ua = PC._ust_adil(L, gol, lam)
            except Exception:
                continue
            pu = 1 / ua
            if not 0.005 < pu < 0.995:
                continue
            if abs(L - round(L)) < 1e-9:                     # tam çizgi (iade): Alt adil oranı ayrıca
                kk = int(round(L)) - gol
                Q = PC._pmf(kk, lam); W = PC._ge(kk + 1, lam); A = 1 - W - Q
                adil = ua if yon == "Üst" else ((1 - Q) / A if A > 1e-9 else 999)
            else:
                adil = ua if yon == "Üst" else 1 / (1 - pu)
            ad = f"{L:g} {yon}"
        S.append((o / adil - 1, ad, o, adil))
    S.sort(key=lambda r: -r[0])
    print(f"\n{'BAHİS':<10} {'1XBET':>7} {'UZLAŞI ADİL':>12} {'FARK':>7}")
    for fark, ad, o, adil in S:
        isaret = "  ✅ DEĞERLİ" if fark >= 0.03 else ("  ~" if fark >= 0 else "")
        print(f"{ad:<10} {o:>7} {adil:>12.2f} {100 * fark:>+6.1f}%{isaret}")


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]) or "Qarabag")
