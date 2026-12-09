"""09.12 kullanıcı: ARB — İY/MS ve DOĞRU SKOR para akışı kaydı (Arbworld moneyway, Betfair). Sadece kayıt + karne, bahis yok.
Sayfalar: maç öncesi /moneyway/football/ht-ft · /correct-score   canlı /moneyway-live/football/ht-ft · /correct-score
Kayıt: arb-para servisinin her turunda (3 dk) okunur; para ya da oran değişince yeni satır (değişmezse 30 dk'da bir).
Sonuç: NowGoal bitmiş maçlar (İY + MS skoru), ARB ile aynı sıkı eşleştirme (Arbworld kısaltmaları, U19/U21 ayrı, ±2 saat, tek aday).
Karne: kapanış (maç başlamadan önceki son okuma) — en çok para giren seçenek ve para − ihtimal farkı en büyük seçenek tuttu mu."""
import json
import re
import sqlite3
import time
import urllib.request
from datetime import datetime, timezone

import arb_para as A

SAYFA = {("htft", 0): "https://arbworld.net/moneyway/football/ht-ft",
         ("cs", 0): "https://arbworld.net/moneyway/football/correct-score",
         ("htft", 1): "https://arbworld.net/moneyway-live/football/ht-ft",
         ("cs", 1): "https://arbworld.net/moneyway-live/football/correct-score"}
AD = {"htft": "İY/MS", "cs": "Doğru Skor"}
MIN_PARA = 100.0           # karnede pazarda en az bu kadar € olsun
MIN_FARK = 0.10


def db(c):
    c.execute("""CREATE TABLE IF NOT EXISTS eksnap (mid INTEGER, pazar TEXT, canli INTEGER, t INTEGER, ko TEXT, lig TEXT, ev TEXT, dep TEXT,
                 oran TEXT, para TEXT, PRIMARY KEY (mid, t))""")
    c.execute("CREATE INDEX IF NOT EXISTS eksnap_mt ON eksnap(mid, t)")
    c.execute("CREATE TABLE IF NOT EXISTS eksonuc (mid INTEGER PRIMARY KEY, fh INTEGER, fa INTEGER, hh INTEGER, ha INTEGER)")


def oku(url):
    req = urllib.request.Request(url, headers=A.UA)
    with urllib.request.urlopen(req, timeout=30) as f:
        s = f.read().decode("utf-8", "replace")
    m = re.search(r'<script[^>]*id="table-snapshot"[^>]*>(.*?)</script>', s, re.S)
    if not m:
        return []
    out = []
    for r in json.loads(m.group(1)).get("data") or []:
        O, V = {}, {}
        for x in r.get("outcomes") or []:
            lb, o = str(x.get("label")), x.get("coef_new") or x.get("coef")
            if lb and o:
                O[lb] = float(o); V[lb] = float(x.get("volume") or 0)
        if O:
            out.append({"mid": r.get("market_id"), "ko": r.get("date"), "lig": r.get("leage") or r.get("league") or "",
                        "ev": r.get("home") or "", "dep": r.get("away") or "", "oran": O, "para": V})
    return out


def tur(c):
    db(c)
    now = int(time.time())
    n = 0
    for (pz, canli), url in SAYFA.items():
        try:
            L = oku(url)
        except Exception as e:
            print("ARB ek", pz, canli, "okunamadı", type(e).__name__)
            continue
        for m in L:
            son = c.execute("SELECT t, oran, para FROM eksnap WHERE mid=? ORDER BY t DESC LIMIT 1", (m["mid"],)).fetchone()
            oj, pj = json.dumps(m["oran"]), json.dumps(m["para"])
            if son and son[2] == pj and (son[1] == oj or now - son[0] < 1800):
                continue
            c.execute("INSERT OR IGNORE INTO eksnap VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (m["mid"], pz, canli, now, m["ko"], m["lig"], m["ev"], m["dep"], oj, pj))
            n += 1
    sonuclandir(c)
    c.commit()
    return n


def ng_skor(ev, dep, bas):
    """NowGoal bitmiş maç -> (MS ev, MS dep, İY ev, İY dep) ya da None. ARB ile aynı sıkı eşleştirme."""
    try:
        import iddaa_ani as IA
        import nowgoal as ng
        ev, dep = A._arb_ad(ev), A._arb_ad(dep)
        e, d, ek = IA._norm(ev), IA._norm(dep), IA._ek2(ev) | IA._ek2(dep)
        if not e or not d:
            return None
        n = sqlite3.connect(f"file:{ng.DB_FILE}?mode=ro", uri=True, timeout=20)
        R = n.execute("SELECT home, away, kickoff_utc, ft_h, ft_a, ht_h, ht_a FROM ng_match WHERE status='finished' AND ft_h IS NOT NULL "
                      "AND kickoff_utc BETWEEN ? AND ?", (datetime.fromtimestamp(bas - 3 * 3600, timezone.utc).strftime("%Y-%m-%d"),
                                                          datetime.fromtimestamp(bas + 3 * 3600, timezone.utc).strftime("%Y-%m-%dT23:59"))).fetchall()
        n.close()
        aday = []
        for h_, a_, ko, fh, fa, hh, ha in R:
            try:
                kt = datetime.fromisoformat(str(ko).replace(" ", "T").replace("Z", "+00:00"))
                kt = kt if kt.tzinfo else kt.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if abs(kt.timestamp() - bas) > 2 * 3600 or IA._ek2(h_) | IA._ek2(a_) != ek:
                continue
            hn, an = IA._norm(h_), IA._norm(a_)
            ok_e = e <= hn if not (e - IA.GENEL) else bool((e & hn) - IA.GENEL)
            ok_d = d <= an if not (d - IA.GENEL) else bool((d & an) - IA.GENEL)
            if ok_e and ok_d:
                aday.append((fh, fa, hh, ha))
        return aday[0] if len(aday) == 1 else None
    except Exception:
        return None


def sonuclandir(c):
    now = time.time()
    for mid, ko, ev, dep in c.execute("SELECT DISTINCT s.mid, s.ko, s.ev, s.dep FROM eksnap s LEFT JOIN eksonuc o ON o.mid=s.mid "
                                      "WHERE o.mid IS NULL").fetchall():
        k = A._ko(ko)
        if not k or not (2.5 * 3600 < now - k.timestamp() < 72 * 3600):
            continue
        r = ng_skor(ev, dep, k.timestamp())
        if r and r[0] is not None:
            c.execute("INSERT OR REPLACE INTO eksonuc VALUES (?,?,?,?,?)", (mid, *r))


def _ms(a, b):
    return "1" if a > b else "2" if b > a else "X"


def tuttu(pz, lb, r):
    """r = (fh, fa, hh, ha)"""
    fh, fa, hh, ha = r
    if pz == "htft":
        if hh is None:
            return None
        return lb == f"{_ms(hh, ha)}/{_ms(fh, fa)}"
    sk = f"{fh}-{fa}"
    if lb == sk:
        return True
    if lb in ("OHW", "OAW", "OD"):
        listede = fh <= 3 and fa <= 3
        return (not listede) and {"OHW": fh > fa, "OAW": fa > fh, "OD": fh == fa}[lb]
    return False


def analiz(O, V):
    top = sum(V.values())
    t = sum(1 / v for v in O.values() if v)
    R = [{"sec": k, "oran": O[k], "ih": (1 / O[k]) / t, "para": V.get(k, 0), "pay": (V.get(k, 0) / top) if top else 0} for k in O]
    for z in R:
        z["fark"] = z["pay"] - z["ih"]
    return top, R


def sayfa(alt="htft"):
    if not A.os.path.exists(A.DB):
        return {}
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    try:
        S = c.execute("SELECT mid, pazar, canli, t, ko, lig, ev, dep, oran, para FROM eksnap WHERE pazar=? ORDER BY t", (alt,)).fetchall()
        SN = {m: (fh, fa, hh, ha) for m, fh, fa, hh, ha in c.execute("SELECT mid, fh, fa, hh, ha FROM eksonuc")}
    except sqlite3.OperationalError:
        return {}
    finally:
        c.close()
    now = time.time()
    M = {}
    for mid, pz, canli, t, ko, lig, ev, dep, oj, pj in S:
        k = A._ko(ko)
        x = M.setdefault(mid, {"mid": mid, "ko": ko, "lig": lig, "mac": f"{ev} - {dep}", "k": k, "ilk_t": t, "kap": None, "son": None, "n": 0})
        x["n"] += 1
        x["son"] = (t, canli, json.loads(oj), json.loads(pj))
        if k and t <= k.timestamp() + 120 and not canli:
            x["kap"] = x["son"]
    on, cn, bt = [], [], []
    KR = {"top": [], "fark": []}
    for x in M.values():
        k = x["k"]
        if not k:
            continue
        x["saat"] = k.astimezone(A.TR).strftime("%d.%m %H:%M")
        t, canli, O, V = x["son"]
        r_ = SN.get(x["mid"])
        x["okuma"] = "son okuma"
        if r_:
            # 09.12 düzeltme: bitmiş maçta SON okuma çoğu zaman maçın son dakikalarından (canlı) — para o anki skora yığılır,
            # ✅ yanıltıcı olur. Bitenlerde MAÇ ÖNCESİ son okuma (kapanış) gösterilir; yoksa canlı olduğu işaretlenir.
            if x["kap"]:
                t, canli, O, V = x["kap"]; x["okuma"] = "maç öncesi son okuma"
            else:
                x["okuma"] = "⚠️ sadece canlı kayıt (maç sırasında) — tahmin sayılmaz"; x["sadece_canli"] = True
        top, R = analiz(O, V)
        x["top"] = round(top)
        x["R"] = [z for z in sorted(R, key=lambda z: -z["para"]) if z["para"] > 0][:4]
        x["an"] = datetime.fromtimestamp(t, A.TR).strftime("%H:%M")
        r = r_
        if r:
            x["skor"] = f"{r[2]}-{r[3]} / {r[0]}-{r[1]}" if alt == "htft" and r[2] is not None else f"{r[0]}-{r[1]}"
            for z in x["R"]:
                z["ok"] = tuttu(alt, z["sec"], r)
            bt.append(x)
            if x["kap"]:                                   # karne: kapanış
                tk, _, Ok, Vk = x["kap"]
                tpk, Rk = analiz(Ok, Vk)
                if tpk >= MIN_PARA:
                    zt = max(Rk, key=lambda z: z["para"])
                    KR["top"].append((tuttu(alt, zt["sec"], r), zt["oran"], zt["ih"]))
                    zf = max(Rk, key=lambda z: z["fark"])
                    if zf["fark"] >= MIN_FARK:
                        KR["fark"].append((tuttu(alt, zf["sec"], r), zf["oran"], zf["ih"]))
        elif k.timestamp() > now:
            on.append(x)
        elif now - k.timestamp() < 3 * 3600:
            cn.append(x)
    karne = []
    for ad, X in (("En çok para giren seçenek", KR["top"]), (f"Para − ihtimal en büyük (+{int(100 * MIN_FARK)}p)", KR["fark"])):
        X = [z for z in X if z[0] is not None]
        if not X:
            continue
        w = sum(1 for z in X if z[0])
        net = sum((z[1] * 0.95 - 1) if z[0] else -1 for z in X)
        karne.append({"ad": ad, "n": len(X), "w": w, "yuz": round(100 * w / len(X)), "bek": round(100 * sum(z[2] for z in X) / len(X)),
                      "roi": round(100 * net / len(X), 1)})
    on.sort(key=lambda x: x["k"]); cn.sort(key=lambda x: x["k"]); bt.sort(key=lambda x: x["k"], reverse=True)
    return {"alt": alt, "ad": AD[alt], "on": on[:60], "cn": cn, "bt": bt[:80], "karne": karne, "n_mac": len(M),
            "n_kayit": len(S), "bekleyen": sum(1 for x in M.values() if x["k"] and x["k"].timestamp() < now - 2.5 * 3600 and x["mid"] not in SN)}
