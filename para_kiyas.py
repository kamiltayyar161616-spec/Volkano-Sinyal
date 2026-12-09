"""09.12 — Betfair para akışı kaynak karşılaştırması (SADECE OKUR): GoalLineExpert vs Arbworld (ARB'nin son okuması)
Aynı maçta: toplam eşleşmiş para, 1/X/2 para payı, oran farkı, verinin tazeliği.
robots.txt: GLE /?page=betfair_money_flow serbest (yasak olan ?ajax=, ?export=csv vb. kullanılmıyor).
  python3 para_kiyas.py
Ayrıca Pattern90 sayfasının veri yapısını gösterir (canlı para akışı var mı)."""
import html
import json
import re
import sqlite3
import statistics
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import arb_para as A

UA = {"User-Agent": "Mozilla/5.0"}
CET = timezone(timedelta(hours=1))      # GLE saatleri Orta Avrupa (kış)


def al(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as f:
        return f.read().decode("utf-8", "replace")


def para(x):
    x = x.replace("€", "").replace(",", "").strip()
    k = 1000 if x.lower().endswith("k") else 1_000_000 if x.lower().endswith("m") else 1
    try:
        return float(x.rstrip("kKmM")) * k
    except ValueError:
        return None


def gle():
    s = al("https://www.goallineexpert.com/?page=betfair_money_flow")
    out = []
    for tr in re.findall(r"<tr>(.*?)</tr>", s, re.S):
        m = re.search(r'gle-bmf-kickoff">\s*<strong>\s*(\d\d:\d\d)\s*</strong>\s*<span>\s*(\d\d\.\d\d\.\d{4})', tr)
        t = re.search(r'gle-bmf-match">\s*<strong>(.*?)</strong>', tr, re.S)
        if not m or not t:
            continue
        ad = html.unescape(re.sub(r"\s+", " ", t.group(1))).strip()
        if "–" not in ad:
            continue
        ev, dep = [x.strip() for x in ad.split("–", 1)]
        sel = re.findall(r'gle-bmf-selection-top"><strong>([^<]*)</strong><span class="gle-bmf-money-share">([\d.]+)%</span>.*?'
                         r'gle-bmf-odd">@\s*([\d.]+)', tr, re.S)
        if len(sel) != 3:
            continue
        ko = datetime.strptime(f"{m.group(2)} {m.group(1)}", "%d.%m.%Y %H:%M").replace(tzinfo=CET)
        V = {k: para(x[0]) for k, x in zip(("1", "x", "2"), sel)}
        out.append({"ev": ev, "dep": dep, "ko": ko, "V": V, "pay": {k: float(x[1]) / 100 for k, x in zip(("1", "x", "2"), sel)},
                    "O": {k: float(x[2]) for k, x in zip(("1", "x", "2"), sel)}, "top": sum(v for v in V.values() if v)})
    return out


def arb():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    R = c.execute("SELECT mid, ko, ev, dep, oran, para, t FROM snap s WHERE pazar='1x2' AND t=(SELECT MAX(t) FROM snap x WHERE x.mid=s.mid) "
                  "AND t > ?", (int(time.time()) - 6 * 3600,)).fetchall()
    c.close()
    out = []
    for mid, ko, ev, dep, oj, pj, t in R:
        k = A._ko(ko)
        if not k:
            continue
        O, V = json.loads(oj), json.loads(pj)
        top = sum(V.values())
        out.append({"ev": ev, "dep": dep, "ko": k, "O": O, "V": V, "top": top, "t": t,
                    "pay": {s: (V.get(s, 0) / top if top else 0) for s in ("1", "x", "2")}})
    return out


def esle(g, L):
    import iddaa_ani as IA
    e, d = IA._norm(A._arb_ad(g["ev"])), IA._norm(A._arb_ad(g["dep"]))
    ek = IA._ek2(g["ev"]) | IA._ek2(g["dep"])
    aday = []
    for x in L:
        if abs((x["ko"] - g["ko"]).total_seconds()) > 2 * 3600 or IA._ek2(x["ev"]) | IA._ek2(x["dep"]) != ek:
            continue
        he, ad_ = IA._norm(A._arb_ad(x["ev"])), IA._norm(A._arb_ad(x["dep"]))
        if ((e & he) - IA.GENEL or (e and e <= he) or (he and he <= e)) and ((d & ad_) - IA.GENEL or (d and d <= ad_) or (ad_ and ad_ <= d)):
            aday.append(x)
    return aday[0] if len(aday) == 1 else None


def main():
    G, L = gle(), arb()
    print(f"\n=== GoalLineExpert {len(G)} maç · Arbworld (ARB son 6 saat) {len(L)} maç ===")
    E = []
    for g in G:
        x = esle(g, L)
        if x:
            E.append((g, x))
    print(f"ikisinde de: {len(E)} · sadece GLE: {len(G) - len(E)} · sadece Arbworld: {len(L) - len(E)}\n")
    oran_t, pay_f, oran_f = [], [], []
    for g, x in sorted(E, key=lambda e: e[0]["ko"]):
        r = g["top"] / x["top"] if x["top"] else None
        pf = max(abs(g["pay"][s] - x["pay"][s]) for s in ("1", "x", "2"))
        of = max(abs(g["O"][s] - float(x["O"].get(s, 0))) / g["O"][s] for s in ("1", "x", "2") if x["O"].get(s))
        if r:
            oran_t.append(r)
        pay_f.append(pf); oran_f.append(of)
        yas = round((time.time() - x["t"]) / 60)
        print(f"{g['ko'].astimezone(A.TR):%d.%m %H:%M} {g['ev'][:22]:<22} - {g['dep'][:22]:<22} GLE {g['top']:>9,.0f}€ "
              f"Arb {x['top']:>9,.0f}€ (×{r:.2f}) · pay farkı {100 * pf:4.1f}p · oran farkı %{100 * of:4.1f} · Arb {yas} dk önce"
              if r else f"{g['ev']} - {g['dep']} Arb toplam 0")
    if E:
        print(f"\nÖZET · {len(E)} ortak maç")
        print(f"  GLE / Arbworld toplam para oranı: medyan ×{statistics.median(oran_t):.2f} (1.00 = aynı)")
        print(f"  1/X/2 para payı en büyük farkı:   medyan {100 * statistics.median(pay_f):.1f} puan · en çok {100 * max(pay_f):.1f}")
        print(f"  oran farkı:                       medyan %{100 * statistics.median(oran_f):.1f}")
        print("  ×1'den büyük = GLE daha fazla para gösteriyor (daha yeni veri ya da farklı sayım)")
    # Pattern90
    try:
        s = al("https://pattern90.com/money-way")
        sc = re.findall(r"<script[^>]*>(.*?)</script>", s, re.S)
        print(f"\n=== Pattern90 · sayfa {len(s)} B · script {len(sc)} ===")
        for k in ("__NEXT_DATA__", "STEAMER", "DRIFTER", "matched", "fetch(", "api", "wss://", "json"):
            i = s.find(k)
            if i >= 0:
                print(f"  [{k}] …{re.sub(chr(10), ' ', s[max(0, i - 120):i + 200])}…")
    except Exception as e:
        print("Pattern90 okunamadı", e)


if __name__ == "__main__":
    main()
