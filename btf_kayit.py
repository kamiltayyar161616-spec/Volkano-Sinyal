"""09.12 kullanıcı: BTFOdds "Betfair Money Way" — maç öncesi + CANLI Betfair 1X2 para akışı (giriş istemez). ARKA PLANDA kayıt.
robots.txt: yasak sadece /admin_back/ /webmail/ /goto/ — kullanılan: sayfanın kendi tablo isteği /classes/soccer/football-odds-trends/money-way.php
3 dk'da bir tek istek (arb-para turu). Para ya da oran değişince yeni satır.
Amaç: CANLIDA hangi tarafa ne kadar YENİ para giriyor (iki okuma arası fark) -> sonuç. Arbworld maç başlayınca 1X2'yi düşürüyordu.
Sonuç: NowGoal (arb_ek.ng_skor). Analiz: python3 btf_kayit.py"""
import html
import json
import re
import sqlite3
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import arb_para as A

CET = timezone(timedelta(hours=1))
GUN = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
PD = {"id": "1", "sport": "soccer", "pg": "soccer/football-odds-trends/money-way", "date": "next-2days", "country": "all",
      "bookie": "12X", "type": "date", "sort": "OV", "oddType": "eu", "tz": "", "upd": 5}


def db(c):
    c.execute("""CREATE TABLE IF NOT EXISTS btf (id INTEGER, t INTEGER, ko INTEGER, lig TEXT, ev TEXT, dep TEXT, canli INTEGER,
                 o1 REAL, ox REAL, o2 REAL, v1 REAL, vx REAL, v2 REAL, top REAL, PRIMARY KEY (id, t))""")
    c.execute("CREATE TABLE IF NOT EXISTS btf_sonuc (id INTEGER PRIMARY KEY, h INTEGER, a INTEGER)")


def _ko(s, now):
    """'Wed 13:00' (Orta Avrupa) -> en yakın tarih (±3 gün)"""
    m = re.match(r"(\w{3})\s+(\d\d):(\d\d)", s or "")
    if not m or m.group(1) not in GUN:
        return None
    n = datetime.fromtimestamp(now, CET)
    for d in range(-3, 4):
        g = n + timedelta(days=d)
        if g.weekday() == GUN[m.group(1)]:
            return int(g.replace(hour=int(m.group(2)), minute=int(m.group(3)), second=0, microsecond=0).timestamp())
    return None


def oku(now):
    u = "https://www.btfodds.com/classes/" + PD["pg"] + ".php?alldata=" + urllib.parse.quote(json.dumps(PD, separators=(",", ":")))
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest", "Referer": "https://www.btfodds.com/"})
    with urllib.request.urlopen(req, timeout=40) as f:
        s = f.read().decode("utf-8", "replace")
    out = []
    for mid, tr in re.findall(r'<tr id="m(\d+)" class="mw"[^>]*>(.*?)</tr>', s, re.S):
        lig = re.search(r'<span class="sort">([^<]*)</span>', tr)
        dt = re.search(r'<td class="date[^"]*">([^<]*)</td>', tr)
        ev = re.search(r'<td class="event"><a [^>]*>(.*?)</a>', tr, re.S)
        if not ev:
            continue
        ad = html.unescape(re.sub(r"<[^>]+>", "", ev.group(1)))
        if " VS " not in ad:
            continue
        e, d = [x.strip() for x in ad.split(" VS ", 1)]
        o = re.findall(r'id="m_\d+_1x2_\d".*?>\s*([\d.]+)\s*</a>', tr, re.S)
        v = re.findall(r'data-volume="([\d.]+)"', tr)
        if len(o) < 3 or len(v) < 4:
            continue
        out.append({"id": int(mid), "lig": html.unescape(lig.group(1)) if lig else "", "ko": _ko(dt.group(1) if dt else "", now),
                    "ev": e, "dep": d, "canli": int("mwlive" in tr), "o": [float(x) for x in o[:3]], "v": [float(x) for x in v[:4]]})
    return out


def tur(c):
    db(c)
    now = int(time.time())
    L = oku(now)
    n = 0
    for m in L:
        son = c.execute("SELECT v1, vx, v2, o1, ox, o2, canli FROM btf WHERE id=? ORDER BY t DESC LIMIT 1", (m["id"],)).fetchone()
        yeni = (*m["v"][:3], *m["o"], m["canli"])
        if son and all(abs((a or 0) - (b or 0)) < 1e-6 for a, b in zip(son, yeni)):
            continue
        c.execute("INSERT OR IGNORE INTO btf VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (m["id"], now, m["ko"], m["lig"], m["ev"], m["dep"], m["canli"], *m["o"], *m["v"][:4]))
        n += 1
    import arb_ek
    for mid, ev, dep, ko in c.execute("SELECT DISTINCT b.id, b.ev, b.dep, b.ko FROM btf b LEFT JOIN btf_sonuc s ON s.id=b.id "
                                      "WHERE s.id IS NULL AND b.ko < ? AND b.ko > ?", (now - 9000, now - 72 * 3600)).fetchall():
        r = arb_ek.ng_skor(ev, dep, ko)
        if r and r[0] is not None:
            c.execute("INSERT OR REPLACE INTO btf_sonuc VALUES (?,?,?)", (mid, r[0], r[1]))
    c.commit()
    if n:
        print(f"📈 BTFOdds {len(L)} maç ({sum(m['canli'] for m in L)} canlı) · +{n} değişim", flush=True)
    return n


def _veri():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    try:
        if not c.execute("SELECT name FROM sqlite_master WHERE name='btf'").fetchone():
            return {}, {}
        S = {r[0]: (r[1], r[2]) for r in c.execute("SELECT id, h, a FROM btf_sonuc")}
        M = {}
        for r in c.execute("SELECT id, t, ko, ev, dep, canli, o1, ox, o2, v1, vx, v2, top, lig FROM btf WHERE t > ? ORDER BY t",
                           (int(time.time()) - 10 * 86400,)):
            M.setdefault(r[0], []).append(r)
        return M, S
    finally:
        c.close()


def karne_hesap(M, S):
    ms = lambda h, a: 0 if h > a else 2 if a > h else 1
    G = {}
    for mid, L in M.items():
        if mid not in S:
            continue
        h, a = S[mid]
        sn = ms(h, a)
        once = [x for x in L if not x[5]]
        canli = [x for x in L if x[5]]
        if once:                                              # kapanış: en çok para giren taraf
            k = once[-1]; V, O = k[9:12], k[6:9]; i = max(range(3), key=lambda j: V[j])
            if k[12] >= 1000:
                G.setdefault("Maç öncesi kapanış · en çok para", []).append((i == sn, O[i]))
        if len(canli) >= 2:                                   # canlıda giren YENİ para: ilk canlı okuma -> son canlı okuma
            V0, V1, O1 = canli[0][9:12], canli[-1][9:12], canli[0][6:9]
            dv = [V1[j] - V0[j] for j in range(3)]
            i = max(range(3), key=lambda j: dv[j])
            if dv[i] >= 1000:
                pay = dv[i] / max(1, sum(max(0, x) for x in dv))
                G.setdefault("Canlıda en çok YENİ para (1.000 €+)", []).append((i == sn, O1[i]))
                if pay >= 0.7:
                    G.setdefault("Canlıda yeni paranın %70+'ı tek tarafa", []).append((i == sn, O1[i]))
                if dv[i] >= 5000:
                    G.setdefault("Canlıda 5.000 €+ yeni para", []).append((i == sn, O1[i]))
    out = []
    for ad, X in G.items():
        w = sum(1 for k, _ in X if k)
        roi = sum((o - 1) * 0.95 if k else -1 for k, o in X) / len(X)
        out.append({"ad": ad, "n": len(X), "w": w, "yuz": round(100 * w / len(X)), "roi": round(100 * roi, 1),
                    "bek": round(100 * sum(1 / o for _, o in X if o) / len(X))})
    return out


def analiz():
    M, S = _veri()
    if not M:
        print("Henüz kayıt yok."); return
    print(f"\n=== BTFOdds · {len(M)} maç kayıtlı · {sum(1 for k in M if k in S)} sonuçlanmış · canlı okuması olan {sum(1 for L in M.values() if any(x[5] for x in L))} ===")
    for k in karne_hesap(M, S):
        print(f"  {k['ad']:<44} n {k['n']:>4} · tuttu %{k['yuz']:>3} · oranın ihtimali %{k['bek']:>3} · ROI {k['roi']:+6.1f}%")


def sayfa():
    """ARB · Betfair Live sekmesi: canlı maçlar (her tarafa toplam + canlıda giren YENİ para + son 10 dk), bitenler, karne"""
    M, S = _veri()
    now = time.time()
    C, B = [], []
    for mid, L in M.items():
        son = L[-1]
        canli = [x for x in L if x[5]]
        if not canli:
            continue
        ko = son[2] or 0
        V, O = son[9:12], son[6:9]
        V0 = canli[0][9:12]
        once10 = [x for x in canli if x[1] <= son[1] - 600]          # 10 dk önceki son okuma
        V10 = once10[-1][9:12] if once10 else V0
        top = son[12] or sum(V) or 1
        yeni = [max(0, V[j] - V0[j]) for j in range(3)]
        y10 = [max(0, V[j] - V10[j]) for j in range(3)]
        x = {"id": mid, "mac": f"{son[3]} - {son[4]}", "lig": son[13], "saat": datetime.fromtimestamp(ko, A.TR).strftime("%d.%m %H:%M") if ko else "?",
             "dk": max(0, int((now - ko) / 60)) if ko else None, "top": round(top), "yeni_top": round(sum(yeni)),
             "S": [{"ad": ("1", "X", "2")[j], "oran": O[j], "para": round(V[j]), "pay": round(100 * V[j] / top),
                    "yeni": round(yeni[j]), "y10": round(y10[j]), "o0": canli[0][6 + j]} for j in range(3)],
             "an": datetime.fromtimestamp(son[1], A.TR).strftime("%H:%M"), "n": len(canli)}
        j = max(range(3), key=lambda j: yeni[j])
        x["lider"] = ("1", "X", "2")[j] if yeni[j] >= 1000 else None
        if mid in S:
            h, a = S[mid]
            x["skor"] = f"{h}-{a}"
            x["sn"] = "1" if h > a else "2" if a > h else "X"
            B.append(x)
        elif son[5] and now - son[1] < 900:
            C.append(x)
    C.sort(key=lambda x: -x["yeni_top"]); B.sort(key=lambda x: x["saat"], reverse=True)
    return {"C": C, "B": B[:60], "karne": karne_hesap(M, S), "n": len(M)}


if __name__ == "__main__":
    analiz()
