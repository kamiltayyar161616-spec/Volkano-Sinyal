"""SAHA - NOWW: Toto'nun Max First / Min Live farki yontemi, TUM burolar (goaloo ~370 buro) uzerinden.
Maca ~3 dk kala okunur; en kucuk farkli taraf tek secim (X cikarsa beraberlik yerine 1/2'den kucuk farkli olan), iddaa'nin o andaki MS oraniyla 50 TL'lik sanal kupon.
iddaa buro havuzuna girmez (marji yuksek). Sadece mac sonucu, cifte sans / kapali yok. Kasa 5000 TL, vergi yok.
  python3 noww.py calis   (servis)
  python3 noww.py rapor   (ozet)"""
import html
import json
import os
import sqlite3
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
DB = os.path.join(KOK, "data", "noww.db")
TR = timezone(timedelta(hours=3))
KASA0, TUTAR = 5000.0, 50.0
HEDEF_SN, EN_GEC_SN = 180, 20        # maca 180 sn kala oku; 20 sn'den az kaldiysa okuma
SONUC_SN = 105 * 60                  # baslamadan bu kadar sonra sonuc sorgula
IPTAL_SAAT = 36                      # sonuc gelmezse iade
AD = ("1", "X", "2")


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS k (iid INTEGER PRIMARY KEY, mac TEXT, lig TEXT, bas INTEGER, mid INTEGER,
                 t INTEGER, fark TEXT, pick INTEGER, favori INTEGER, ortak INTEGER, ms TEXT, oran REAL, tutar REAL,
                 durum TEXT, neden TEXT, h INTEGER, a INTEGER, net REAL, sonuc_t INTEGER, n_buro INTEGER, atilan INTEGER)""")
    c.commit()
    return c


def kasa(c):
    net = c.execute("SELECT COALESCE(SUM(net), 0) FROM k WHERE durum IN ('kazandi','kaybetti')").fetchone()[0]
    acik = c.execute("SELECT COALESCE(SUM(tutar), 0) FROM k WHERE durum='acik'").fetchone()[0]
    return KASA0 + net, acik


def _mods():
    import iddaa_ani as IA
    import toto_tab as T
    return IA, T


def _ts(s):
    try:
        d = datetime.fromisoformat(str(s).strip())
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.timestamp()
    except Exception:
        return None


def _ms(O):
    """iddaa oranlari {(st, sov, secenek): oran} -> [1, X, 2] (mac sonucu pazari st=1)"""
    X = {k[2]: v for k, v in O.items() if k[0] == "1" and k[1] == ""}
    ad = {"1": 0, "0": 1, "x": 1, "2": 2}
    r = [None, None, None]
    for n, v in X.items():
        i = ad.get(str(n).lower())
        if i is not None:
            r[i] = v
    if None in r and len(X) == 3:
        r = list(X.values())
    return r if None not in r and all(x > 1 for x in r) else None


def _detay(IA, iid):
    try:
        d = IA.SI.get(IA.DETAY.format(iid), timeout=10).json().get("data") or {}
        return (d.get("events") or [d])[0] if isinstance(d, dict) and d.get("events") else d
    except Exception:
        return None


def _bulten(IA):
    L, now = [], time.time()
    for e in IA._events_onu():
        try:
            b = IA._bas(e)
            ev, dep = e.get("hn"), e.get("an")
            if not (now < b <= now + 3600) or not ev or not dep:
                continue
            L.append({"iid": e["i"], "mac": f"{ev} - {dep}", "ev": ev, "dep": dep, "ci": e.get("ci"), "bas": b})
        except Exception:
            continue
    return L


def _ng_satirlari(IA, ng):
    cn = ng._conn()
    try:
        R, now = [], time.time()
        for r in cn.execute("SELECT mid, home, away, kickoff_utc FROM ng_match ORDER BY rowid DESC LIMIT 8000"):
            t = _ts(r["kickoff_utc"])
            if t is None or not (now - 3 * 3600 <= t <= now + 6 * 3600):
                continue
            h, a = r["home"] or "", r["away"] or ""
            R.append((r["mid"], h, a, t, IA._norm(h), IA._norm(a), IA._ek2(h) | IA._ek2(a)))
        return R
    finally:
        cn.close()


def _esle(IA, ev, dep, bas, R):
    e, d = IA._norm(ev), IA._norm(dep)
    if not e or not d:
        return None
    ek = IA._ek2(ev) | IA._ek2(dep)
    aday = []
    for mid, h, a, t, nh, na, hek in R:
        if abs(t - bas) > 3600:
            continue
        if not ((e & nh) - IA.GENEL) or not ((d & na) - IA.GENEL) or hek != ek:
            continue
        aday.append((len(e & nh) + len(d & na), mid))
    if not aday:
        return None
    aday.sort(reverse=True)
    return aday[0][1] if len(aday) == 1 or aday[0][0] > aday[1][0] else None


def _isle(IA, T, e, R):
    try:
        try:
            lig = IA.lig_ad(e.get("ci"))
        except Exception:
            lig = ""
        mid = _esle(IA, e["ev"], e["dep"], e["bas"], R)
        if mid is None:
            return {"lig": lig, "neden": "NowGoal'da eşleşmedi"}
        d = _detay(IA, e["iid"])
        ms = _ms(IA.oranlar(d)) if d else None
        if not ms:
            return {"lig": lig, "mid": mid, "neden": "iddaa MS oranı yok"}
        P = T.parse(T._fetch(mid), datetime.fromtimestamp(e["bas"], tz=timezone.utc), {"t3": None})
        S = T.secim(P, "t3") if P else None
        if not S:
            return {"lig": lig, "mid": mid, "neden": "büro oranı yok"}
        p = S["kucuk"]
        if p == 1:  # beraberlik oynanmaz: 1 ve 2'den küçük farklı olana oyna
            p = 0 if S["fark"][0] <= S["fark"][2] else 2
        return {"lig": lig, "mid": mid, "fark": S["fark"], "pick": p, "favori": S["favori"],
                "ortak": 1 if p == S["favori"] else 0, "ms": ms, "oran": ms[p],
                "n_buro": P["t3"]["n"], "atilan": P["t3"]["atilan"]}
    except Exception as ex:
        return {"tekrar": True, "neden": f"{type(ex).__name__} {str(ex)[:80]}"}


def _kaydet(c, e, r):
    t = int(time.time())
    if "pick" not in r:
        c.execute("INSERT OR IGNORE INTO k (iid, mac, lig, bas, mid, t, durum, neden) VALUES (?,?,?,?,?,?,'atlandi',?)",
                  (e["iid"], e["mac"], r.get("lig"), int(e["bas"]), r.get("mid"), t, r.get("neden")))
        return
    kas, acik = kasa(c)
    durum, neden = ("atlandi", "kasa yetersiz") if kas - acik < TUTAR else ("acik", None)
    c.execute("""INSERT OR IGNORE INTO k (iid, mac, lig, bas, mid, t, fark, pick, favori, ortak, ms, oran, tutar, durum, neden, n_buro, atilan)
                 VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (e["iid"], e["mac"], r["lig"], int(e["bas"]), r["mid"], t, json.dumps(r["fark"]), r["pick"], r["favori"], r["ortak"],
               json.dumps(r["ms"]), r["oran"], TUTAR, durum, neden, r["n_buro"], r["atilan"]))


def _sonuclandir(c, IA, T):
    now = time.time()
    A = c.execute("SELECT * FROM k WHERE durum='acik' AND bas < ?", (now - SONUC_SN,)).fetchall()
    if not A:
        return
    cn = T.ng._conn()
    try:
        for r in A:
            sk = None
            try:
                if r["mid"]:
                    x = cn.execute("SELECT ft_h, ft_a FROM ng_match WHERE mid=?", (r["mid"],)).fetchone()
                    if x and x["ft_h"] is not None and x["ft_a"] is not None:
                        sk = (int(x["ft_h"]), int(x["ft_a"]))
                if sk is None:
                    g = IA.goaloo_sonuc(r["mac"], r["bas"])
                    if g:
                        sk = (g[0], g[1])
            except Exception as ex:
                log("sonuç hatası", r["mac"], type(ex).__name__, str(ex)[:80])
            if sk:
                res = 0 if sk[0] > sk[1] else (1 if sk[0] == sk[1] else 2)
                if res == r["pick"]:
                    d, net = "kazandi", round(r["tutar"] * (r["oran"] - 1), 2)
                else:
                    d, net = "kaybetti", -r["tutar"]
                c.execute("UPDATE k SET durum=?, h=?, a=?, net=?, sonuc_t=? WHERE iid=?", (d, sk[0], sk[1], net, int(now), r["iid"]))
                log("SONUÇ", r["mac"], f"{sk[0]}-{sk[1]}", "seçim", AD[r["pick"]], d, net)
            elif now - r["bas"] > IPTAL_SAAT * 3600:
                c.execute("UPDATE k SET durum='sonucsuz', net=0, sonuc_t=? WHERE iid=?", (int(now), r["iid"]))
        c.commit()
    finally:
        cn.close()


def calis():
    IA, T = _mods()
    c = db()
    yapilan = {r[0] for r in c.execute("SELECT iid FROM k")}
    bul, ngr, son_sonuc = {"t": 0, "L": []}, {"t": 0, "R": []}, 0
    log("NOWW başladı · tüm bürolar Max First ÷ Min Live · maça ~3 dk kala · 50 ₺ sanal kupon, kasa 5000 ₺")
    while True:
        try:
            now = time.time()
            if now - bul["t"] >= 90:
                bul["L"], bul["t"] = _bulten(IA), now
            if now - ngr["t"] >= 300:
                ngr["R"], ngr["t"] = _ng_satirlari(IA, T.ng), now
            due = sorted((e for e in bul["L"] if e["iid"] not in yapilan and EN_GEC_SN <= e["bas"] - now <= HEDEF_SN),
                         key=lambda e: e["bas"])
            if due:
                with ThreadPoolExecutor(max_workers=4) as ex:
                    S = list(ex.map(lambda e: _isle(IA, T, e, ngr["R"]), due))
                for e, r in zip(due, S):
                    if r.get("tekrar"):
                        log("tekrar denenecek", e["mac"], r.get("neden"))
                        continue
                    _kaydet(c, e, r)
                    yapilan.add(e["iid"])
                    if "pick" in r:
                        log("KUPON", e["mac"], "seçim", AD[r["pick"]], "oran", r["oran"], "fark%", r["fark"], "büro", r["n_buro"])
                    else:
                        log("atlandı", e["mac"], r.get("neden"))
                c.commit()
            if now - son_sonuc >= 300:
                _sonuclandir(c, IA, T)
                son_sonuc = now
        except Exception as ex:
            log("HATA", type(ex).__name__, str(ex)[:200])
            time.sleep(10)
        time.sleep(15)


# ------------------------------------------------------------------ sayfa
CSS = """body{margin:0;background:#0b1220;color:#e6edf7;font:14px/1.45 -apple-system,Segoe UI,Roboto,sans-serif}
.w{max-width:980px;margin:0 auto;padding:14px}h1{font-size:22px;margin:6px 0 2px}
.s{color:#8ea0bd;font-size:13px;margin-bottom:10px}.k{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:12px 0}
@media(min-width:700px){.k{grid-template-columns:repeat(4,1fr)}}
.c{background:#111a2e;border:1px solid #1f2d4a;border-radius:12px;padding:10px 12px}.c b{display:block;font-size:20px}
.c i{font-style:normal;color:#8ea0bd;font-size:12px}.sc{overflow-x:auto;margin-bottom:16px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:7px 6px;border-bottom:1px solid #1a2744;text-align:left;vertical-align:top}
th{color:#8ea0bd;font-weight:600;font-size:12px}.g{color:#3ddc97}.r{color:#ff6b6b}.o{color:#f5a524}a{color:#7aa7ff}h2{font-size:16px;margin:16px 0 6px}"""


def _fm(ts):
    return datetime.fromtimestamp(ts, TR).strftime("%d.%m %H:%M")


def _renk(x):
    return "g" if x > 0 else ("r" if x < 0 else "")


def sayfa():
    from flask import request, jsonify
    c = db()
    kas, acik = kasa(c)
    if request.args.get("json"):
        return jsonify({"kasa": kas, "acik": acik, "kuponlar": [dict(r) for r in c.execute("SELECT * FROM k ORDER BY bas DESC LIMIT 3000")]})
    S = c.execute("SELECT durum, net, tutar, ortak FROM k WHERE durum IN ('kazandi','kaybetti')").fetchall()

    def ist(X):
        n = len(X)
        w = sum(1 for x in X if x["durum"] == "kazandi")
        net = sum(x["net"] or 0 for x in X)
        st = sum(x["tutar"] for x in X)
        return n, w, (100 * w / n if n else 0), net, (100 * net / st if st else 0)

    karne = ""
    for ad, X in (("Tümü", S), ("Favori = en küçük fark", [x for x in S if x["ortak"] == 1]),
                  ("Favori ≠ en küçük fark", [x for x in S if x["ortak"] == 0])):
        n, w, ia, net, roi = ist(X)
        karne += (f'<tr><td>{ad}</td><td>{n}</td><td>{w}</td><td>%{ia:.0f}</td>'
                  f'<td class="{_renk(net)}">{net:+.0f} ₺</td><td class="{_renk(roi)}">%{roi:+.0f}</td></tr>')
    satir = ""
    n_acik = 0
    for r in c.execute("SELECT * FROM k WHERE durum != 'atlandi' ORDER BY bas DESC LIMIT 200"):
        r = dict(r)
        fark = json.loads(r["fark"]) if r["fark"] else []
        fk = " · ".join((f"<b>{x}</b>" if i == r["pick"] else str(x)) for i, x in enumerate(fark))
        d = r["durum"]
        if d == "kazandi":
            dt = f'<span class="g">✅ {r["net"]:+.0f} ₺</span>'
        elif d == "kaybetti":
            dt = f'<span class="r">❌ {r["net"]:+.0f} ₺</span>'
        elif d == "acik":
            n_acik += 1
            dt = '<span class="o">⏳ açık</span>'
        else:
            dt = "↩ iade"
        skor = f'{r["h"]}-{r["a"]}' if r["h"] is not None else "–"
        satir += (f'<tr><td>{_fm(r["bas"])}</td><td>{html.escape(r["mac"])}<br><span class="s">{html.escape(r["lig"] or "")}</span></td>'
                  f'<td><b>{AD[r["pick"]]}</b></td><td>{r["oran"]:.2f}</td><td>{fk}</td><td>{skor}</td><td>{dt}</td></tr>')
    atl = c.execute("SELECT neden, COUNT(*) AS n FROM k WHERE durum='atlandi' GROUP BY neden ORDER BY n DESC").fetchall()
    atl_s = " · ".join(f'{html.escape(x["neden"] or "?")}: {x["n"]}' for x in atl) or "yok"
    n, w, ia, net, roi = ist(S)
    kart = lambda a, b, cl="": f'<div class="c"><i>{a}</i><b class="{cl}">{b}</b></div>'
    return ('<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="refresh" content="60"><title>NOWW</title><style>' + CSS + '</style></head><body><div class="w">'
            '<div class="s"><a href="/">← SAHA</a> · <a href="/noww?json=1">⬇ JSON indir</a></div>'
            '<h1>⚖️ NOWW</h1><div class="s">Tüm bürolar Max First ÷ Min Live farkı · en küçük farklı taraf · maça ~3 dk kala · '
            'iddaa oranıyla 50 ₺ sanal kupon · sadece maç sonucu</div><div class="k">'
            + kart("Kasa", f"{kas:.0f} ₺") + kart("Net", f"{kas - KASA0:+.0f} ₺", _renk(kas - KASA0))
            + kart("Açık kupon", f"{n_acik} · {acik:.0f} ₺", "o") + kart("İsabet", f"%{ia:.0f} ({w}/{n})") +
            '</div><h2>Karne</h2><div class="sc"><table><tr><th>Grup</th><th>Kupon</th><th>Tuttu</th><th>İsabet</th><th>Net</th><th>ROI</th></tr>'
            + karne + '</table></div><h2>Kuponlar</h2><div class="sc"><table><tr><th>Saat</th><th>Maç</th><th>Seçim</th><th>Oran</th>'
            '<th>Fark % (1 · X · 2)</th><th>Skor</th><th>Durum</th></tr>' + satir + '</table></div>'
            f'<div class="s">Atlananlar: {atl_s}</div></div></body></html>')


def rapor():
    c = db()
    kas, acik = kasa(c)
    S = c.execute("SELECT durum, net, tutar FROM k WHERE durum IN ('kazandi','kaybetti')").fetchall()
    w = sum(1 for x in S if x["durum"] == "kazandi")
    st = sum(x["tutar"] for x in S)
    net = sum(x["net"] for x in S)
    print(f"kasa {kas:.0f} ₺ · açık {acik:.0f} ₺ · biten {len(S)} · tuttu {w} · net {net:+.0f} ₺ · ROI %{(100 * net / st if st else 0):+.1f}")
    print("atlananlar:", dict(Counter(r[0] for r in c.execute("SELECT neden FROM k WHERE durum='atlandi'"))))


if __name__ == "__main__":
    calis() if (sys.argv[1:] or ["rapor"])[0] == "calis" else rapor()