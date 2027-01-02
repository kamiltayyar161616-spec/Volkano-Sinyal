"""SMARKETS TAKİP (02.01 kullanıcı: "Kur bakalım deneyelim") — SANAL, gerçek bahis yok, bota dokunmaz.
Kural (02.01'de sabitlendi): açılışta favori olan tarafın (en az 5 sitenin ortancası) Smarkets oranı, açılıştan SAHA'nın maça ≤90 dk kala kaydettiği orana %5-10 düşmüşse o favoriye MS.
Oran = sinyal gelir gelmez o anki gerçek Volkano oranı (02.01 kullanıcı; önce maça 5 dk kala idi). Alınamazsa maç başlayana kadar dakikada bir denenir, yine yoksa kupon açılmaz. Maça 5 dk kala oran bir kez daha okunur, sadece karşılaştırma için (kap). Kupon sabit 2 €, kasa 100 €, vergi %12 her kazanan kuponun net kârından. 48 saatte sonucu gelmeyen maç iade.
Siteye ek istek atmaz (NowGoal kaydını okur), yalnız sinyal maçında Volkano'ya bakar.   python3 smarkets_takip.py calis · rapor"""
import json, os, sqlite3, sys, time, traceback
from datetime import datetime, timezone
from statistics import median
KOK = os.path.dirname(os.path.abspath(__file__)); D = os.environ.get("SAHA_DATA", KOK + "/data"); DB = D + "/smarkets.db"
KASA, TUTAR, VERGI, HEDEF, ALT, UST, SITE, KALA, IADE = 100.0, 2.0, .12, 100, -.10, -.05, 5, 300, 48 * 3600
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat(); saat = lambda t, f="%d.%m %H:%M": time.strftime(f, time.gmtime(t + 10800))


def ts(s):
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00")); return int((d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp())


def db():
    c = sqlite3.connect(DB, timeout=30); c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS bak (mid INTEGER PRIMARY KEY, ko INTEGER, sm INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS s (mid INTEGER PRIMARY KEY, ko INTEGER, t INTEGER, ev TEXT, dep TEXT, lig TEXT, sec TEXT, ilk REAL, son REAL, dus REAL, oran REAL, au TEXT, ot INTEGER, durum TEXT DEFAULT 'bekliyor', h INTEGER, a INTEGER)")
    if "kap" not in {r[1] for r in c.execute("PRAGMA table_info(s)")}: c.execute("ALTER TABLE s ADD COLUMN kap REAL")
    return c


def sinyal(W):
    """watch sözlüğü -> (taraf 0/1/2, ilk, son, düşüş) ya da None. Taramadaki hesapla aynı."""
    p = lambda o: [1 / x / sum(1 / y for y in o) for x in o]; O, Q = [], []
    for ad, x in W.items():
        o, q = x.get("o"), x.get("c")
        if ad == "Volkano" or not o or not q or min(*o[:3], *q[:3]) <= 1 or not .94 < sum(1 / v for v in o[:3]) < 1.45 or not .94 < sum(1 / v for v in q[:3]) < 1.45: continue
        O.append(p(o[:3])); Q.append(p(q[:3]))
        if ad == "Smarkets": so, sq = o[:3], q[:3]; sp = Q[-1]
    if len(O) < SITE or not any(a == "Smarkets" for a in W): return None
    try: sp
    except NameError: return None
    P0 = [median(x[i] for x in O) for i in range(3)]; P1 = [median(x[i] for x in Q) for i in range(3)]; z = sum(P1)
    if max(abs(sp[i] - P1[i] / z) for i in range(3)) > .20: return None      # Smarkets son oranı piyasadan kopuk (hatalı okuma)
    f = P0.index(max(P0)); d = sq[f] / so[f] - 1
    return (f, so[f], sq[f], d) if ALT <= d < UST else None


def volkano(ev, dep, ko):
    import joe
    z = joe._vk_pazarlar(ev, dep, ko) or {}; ms = (z.get("1") or {}).get("") or {}; g = z.get("18") or {}
    return [ms.get(k) for k in "1X2"], {f"{k}{l}": (g.get(str(l)) or {}).get(y) for l in (1.5, 2.5) for k, y in (("A", "UNDER"), ("U", "OVER"))}


def tur(c, log=print):
    now = int(time.time()); n = sqlite3.connect(f"file:{D}/nowgoal.db?mode=ro", uri=True, timeout=60); var = {r[0] for r in c.execute("SELECT mid FROM bak WHERE ko > ?", (now - 7200,))}
    for mid, ev, dep, ko, lig, oj in n.execute("SELECT mid, home, away, kickoff_utc, COALESCE(NULLIF(league_vk,''), league_ng), odds_json FROM ng_match WHERE odds_final=1 AND odds_json IS NOT NULL AND home IS NOT NULL AND away IS NOT NULL AND kickoff_utc BETWEEN ? AND ?", (iso(now + 60), iso(now + 5700))).fetchall():
        if mid in var: continue
        try: W = (json.loads(oj) or {}).get("watch") or {}; x = sinyal(W); k = ts(ko)
        except (ValueError, TypeError, KeyError, ZeroDivisionError): continue
        c.execute("INSERT OR IGNORE INTO bak VALUES (?,?,?)", (mid, k, int("Smarkets" in W)))
        if x: c.execute("INSERT OR IGNORE INTO s (mid, ko, t, ev, dep, lig, sec, ilk, son, dus) VALUES (?,?,?,?,?,?,?,?,?,?)", (mid, k, now, ev, dep, lig, "1X2"[x[0]], x[1], x[2], round(x[3], 4))); log(saat(now), "SİNYAL", ev, "-", dep, "1X2"[x[0]], x[1], "->", x[2], flush=True)
    c.commit()
    for r in c.execute("SELECT * FROM s WHERE durum='bekliyor'").fetchall():
        k = n.execute("SELECT kickoff_utc FROM ng_match WHERE mid=?", (r["mid"],)).fetchone(); ko = ts(k[0]) if k and k[0] else r["ko"]
        if ko != r["ko"]: c.execute("UPDATE s SET ko=? WHERE mid=?", (ko, r["mid"])); c.commit()
        if now >= ko: c.execute("UPDATE s SET durum='oran yok' WHERE mid=?", (r["mid"],)); c.commit(); log(saat(now), "Volkano oranı alınamadı", r["ev"], flush=True); continue
        try: ms, au = volkano(r["ev"], r["dep"], ko)
        except Exception as e: log(saat(now), "Volkano hata", repr(e)[:120], flush=True); continue
        o = ms["1X2".index(r["sec"])]
        if o and o > 1 and time.time() < ko: c.execute("UPDATE s SET oran=?, au=?, ot=?, durum='açık' WHERE mid=?", (o, json.dumps(au), int(time.time()), r["mid"])); c.commit(); log(saat(now), "KUPON", r["ev"], "-", r["dep"], r["sec"], "@", o, flush=True)
    for r in c.execute("SELECT * FROM s WHERE durum='açık' AND kap IS NULL AND ko > ? AND ko <= ?", (now, now + KALA)).fetchall():      # kapanış oranı, yalnız kayıt
        try: o = volkano(r["ev"], r["dep"], r["ko"])[0]["1X2".index(r["sec"])]
        except Exception: continue
        if o and o > 1 and time.time() < r["ko"]: c.execute("UPDATE s SET kap=? WHERE mid=?", (o, r["mid"])); c.commit()
    A = c.execute("SELECT mid, ko, sec FROM s WHERE durum='açık' AND ko < ?", (now - 105 * 60,)).fetchall()
    if A:
        R = {str(r["mid"]): n.execute("SELECT ft_h, ft_a FROM ng_match WHERE mid=?", (r["mid"],)).fetchone() for r in A}
        gec = [str(r["mid"]) for r in A if now - r["ko"] > 3 * 3600 and not (R[str(r["mid"])] and R[str(r["mid"])][0] is not None)]
        if gec:
            try: import oto_tahmin as O; R.update(O._sonuclar(gec))
            except Exception: pass
        for r in A:
            x = R.get(str(r["mid"]))
            if x and x[0] is not None and x[1] is not None: k = "1" if x[0] > x[1] else "2" if x[0] < x[1] else "X"; c.execute("UPDATE s SET h=?, a=?, durum=? WHERE mid=?", (x[0], x[1], "kazandı" if k == r["sec"] else "kaybetti", r["mid"]))
            elif now - r["ko"] > IADE: c.execute("UPDATE s SET durum='iade' WHERE mid=?", (r["mid"],))
        c.commit()
    n.close()


def sayfa():
    d = dict(A=[], B=[], bekle=[], kasa=KASA, hedef=HEDEF, kalan=HEDEF, k=dict(n=0, kar=0), tablo=[], yok=0, bakildi=0, yas=None)
    if not os.path.exists(DB): return d
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=20); c.row_factory = sqlite3.Row; now = time.time(); kasa, kar, S = KASA, 0.0, []
    for r in c.execute("SELECT * FROM s ORDER BY ko, mid"):
        x = dict(r, kapanis=r["kap"] if "kap" in r.keys() else None, saat=saat(r["ko"]), osaat=saat(r["ot"], "%H:%M") if r["ot"] else "", yuz=round(-100 * r["dus"], 1), ad={"1": r["ev"], "2": r["dep"], "X": "Beraberlik"}[r["sec"]], au=json.loads(r["au"]) if r["au"] else {})
        if r["durum"] == "bekliyor": x["dk"] = max(0, int((r["ko"] - now) / 60)); d["bekle"].append(x)
        elif r["durum"] == "açık": d["A"].append(x)
        elif r["durum"] == "oran yok": d["yok"] += 1
        else: x["kar"] = TUTAR * (r["oran"] - 1) * (1 - VERGI) if r["durum"] == "kazandı" else -TUTAR if r["durum"] == "kaybetti" else 0.0; kasa += x["kar"]; kar += x["kar"]; x["kasa"] = round(kasa, 2); d["B"].append(x); S.append(x) if r["durum"] != "iade" else None
    def kr(L): m = len(L); w = sum(x["durum"] == "kazandı" for x in L); q = sum(x["kar"] for x in L); return dict(n=m, pct=round(100 * w / m) if m else None, kar=round(q, 2), roi=round(100 * q / (TUTAR * m), 1) if m else None)
    ar = lambda f, A: [(ad, kr([x for x in S if lo <= f(x) < hi])) for ad, lo, hi in A]
    TB = [("Volkano oranı", ar(lambda x: x["oran"], [("1.50 altı", 0, 1.5), ("1.50 - 1.69", 1.5, 1.7), ("1.70 - 1.99", 1.7, 2), ("2.00 ve üstü", 2, 999)])), ("Smarkets ne kadar düştü", ar(lambda x: -100 * x["dus"], [("%5 - 6", 0, 6), ("%6 - 7", 6, 7), ("%7 - 8", 7, 8), ("%8 - 10", 8, 99)])), ("Favori", [("Ev sahibi", kr([x for x in S if x["sec"] == "1"])), ("Deplasman", kr([x for x in S if x["sec"] == "2"]))])]
    d["tablo"] = [(b, [(a, k, None) for a, k in L if k["n"]]) for b, L in TB if any(k["n"] for _, k in L)]
    n = len(S); d.update(kasa=round(kasa, 2), kalan=max(0, HEDEF - n), k=dict(n=n, w=sum(x["durum"] == "kazandı" for x in S), kar=round(kar, 2), pct=round(100 * sum(x["durum"] == "kazandı" for x in S) / n) if n else None, oran=round(sum(x["oran"] for x in S) / n, 2) if n else None, roi=round(100 * kar / (TUTAR * n), 1) if n else None))
    d["bakildi"] = c.execute("SELECT COUNT(*) FROM bak WHERE sm=1 AND ko > ?", (now - 86400,)).fetchone()[0]; d["B"] = d["B"][::-1][:150]; c.close()
    try: d["yas"] = int((now - os.path.getmtime(D + "/smarkets_nabiz")) / 60)
    except OSError: pass
    return d


if __name__ == "__main__":
    if sys.argv[1:] == ["calis"]:
        sys.path.insert(0, KOK); c = db(); print("başladı", flush=True)
        while True:
            try: tur(c); open(D + "/smarkets_nabiz", "w").close()
            except Exception: print(traceback.format_exc()[-600:], flush=True)
            time.sleep(60)
    d = sayfa(); k = d["k"]; print(f"kasa {d['kasa']:.2f} € · biten {k['n']}" + (f" · tuttu %{k['pct']} · ort. oran {k['oran']} · kazanç {k['kar']:+.2f} € ({k['roi']:+.1f}%)" if k["n"] else "") + f" · açık {len(d['A'])} · sinyal bekleyen {len(d['bekle'])} · Volkano oranı alınamayan {d['yok']} · son 24 saatte Smarkets'i olan maç {d['bakildi']}")
