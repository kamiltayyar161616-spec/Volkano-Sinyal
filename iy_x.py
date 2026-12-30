"""30.12 kullanıcı onaylı TAKİP: iddaa 2.5 Üst oranı >= 2.20 olan maçlarda İLK YARI BERABERE (X). SADECE KAYIT, bahis yok.
DONDURULMUŞ KURAL: maç başlamadan son iddaa 2.5 Üst >= 2.20 -> İY X. Sonuç iddaa oranıyla (vergisiz) ve Volkano oranıyla (%12 vergili), 1'er birim.
Tarama 10 dk'da bir: iddaa bülteni (1 istek) + yalnız aday maçlar için Volkano.
  python3 iy_x.py tara (bülteni tara, listele) · kur (arka plan servisi) · rapor · calis"""
import json, os, sqlite3, subprocess, sys, time, traceback, urllib.request
KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK); D = os.path.join(KOK, "data"); DB = os.path.join(D, "iy_x.db")
ESIK, TUR = 2.20, 600
sa = lambda t: time.strftime("%d.%m %H:%M", time.gmtime(t + 10800))


def get(u):
    r = urllib.request.Request("https://sportsbookv2.iddaa.com/sportsbook/" + u, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(r, timeout=30) as f: return json.loads(f.read().decode("utf-8"))


def db():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("CREATE TABLE IF NOT EXISTS k (iid INTEGER PRIMARY KEY, ko INTEGER, mac TEXT, ilk_t INTEGER, son_t INTEGER, ust REAL, ix REAL, vt INTEGER, vust REAL, vx REAL, ilk_ust REAL, ilk_ix REAL, ilk_vx REAL)")
    return c


def iddaa_oku(e):
    u = x = None
    for m in e.get("m", []):
        for o in m.get("o", []):
            n = str(o.get("n")).strip().lower()
            if m.get("st") == 101 and str(m.get("sov")) in ("2.5", "2,5") and n in ("üst", "ust"): u = o.get("odd")
            if m.get("st") == 88 and n in ("0", "x"): x = o.get("odd")
    return u, x


def volkano(ev, dep, ko):
    """-> (2.5 Üst, İY X) · maç bulunamazsa None"""
    import iyms_kars as IK, oto_tahmin as O
    from datetime import datetime, timezone
    v, fx = IK._vk_fx(); a, b = IK._ing(ev or ""), IK._ing(dep or "")
    m = O.vk_fx_esle(fx, [(ev, dep), (a, b), (IK._U.get(a.lower(), a), IK._U.get(b.lower(), b))], datetime.fromtimestamp(ko, timezone.utc).isoformat())
    i = next((m[k] for k in ("id", "mac_id", "ai", "event_id") if m.get(k)), None) if m else None
    if i is None: return None
    d = v.get("Offer/GetEventMarkets", [("eventIds", i), ("dpId", v.DP_ID)]); e = d[0] if isinstance(d, list) and d else d; u = x = None; time.sleep(.3)
    for p in (e or {}).get("m", []):
        for q in p.get("b", []):
            try: od = float(q.get("od"))
            except (TypeError, ValueError): continue
            n = str(q.get("n")).strip().lower()
            if str(p.get("id")) == "18" and str(q.get("bl")) not in ("None", "") and float(q["bl"]) == 2.5 and n in ("over", "više", "vise"): u = od
            if str(p.get("id")) == "60" and n in ("x", "0"): x = od
    return u, x


def tara(yaz=print):
    now = int(time.time()); c = db(); L = []; n = nu = 0
    for e in get("events?st=1&type=0&version=0")["data"]["events"]:
        if e.get("sid") != 1: continue
        ko = float(e.get("d") or 0); ko = int(ko / 1000 if ko > 1e12 else ko)
        if ko <= now: continue
        n += 1; u, x = iddaa_oku(e); nu += bool(u)
        var = c.execute("SELECT 1 FROM k WHERE iid=?", (e["i"],)).fetchone()
        if not u or (u < ESIK and not var): continue
        if not x:
            try: d = get(f"event/{e['i']}").get("data") or {}; x = iddaa_oku((d.get("events") or [d])[0])[1]
            except Exception: pass
        try: vk = volkano(e.get("hn"), e.get("an"), ko)
        except Exception as ex: vk = None; yaz("Volkano hatası", type(ex).__name__, str(ex)[:80])
        vu, vx = vk or (None, None)
        c.execute("""INSERT INTO k VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(iid) DO UPDATE SET ko=excluded.ko, son_t=excluded.son_t, ust=excluded.ust, ix=COALESCE(excluded.ix, ix),
                     vt=CASE WHEN excluded.vx IS NULL THEN vt ELSE excluded.vt END, vust=COALESCE(excluded.vust, vust), vx=COALESCE(excluded.vx, vx), ilk_vx=COALESCE(ilk_vx, excluded.vx), ilk_ix=COALESCE(ilk_ix, excluded.ix)""",
                  (e["i"], ko, f"{e.get('hn')} - {e.get('an')}", now, now, u, x, now if vx else None, vu, vx, u, x, vx)); c.commit()
        if u >= ESIK: L.append((ko, f"{e.get('hn')} - {e.get('an')}", u, x, "maç bulunamadı" if vk is None else f"Üst {vu or '-'} · İY X {vx or 'yok'}"))
    return n, nu, sorted(L, key=lambda z: z[:2])


def rapor():
    c = db(); now = time.time(); SK = {}
    for p, q in (("acilis.db", "SELECT iid, ih, ia FROM m WHERE ih IS NOT NULL"), ("iddaa_skor.db", "SELECT iid, iy_ev, iy_dep FROM s WHERE iy_ev IS NOT NULL AND durum='6'")):
        try: SK.update({i: (a, b) for i, a, b in sqlite3.connect(f"file:{D}/{p}?mode=ro", uri=True, timeout=30).execute(q)})
        except Exception as e: print(p, str(e)[:60])
    A = [r for r in c.execute("SELECT iid, ko, mac, ust, ix, vx FROM k WHERE ko < ? AND ust >= ? ORDER BY ko", (now - 3600, ESIK))]; B = [r for r in A if r[0] in SK]
    w = lambda r: SK[r[0]][0] == SK[r[0]][1]
    for r in B[-15:]: print(sa(r[1]), r[2], f"| Üst {r[3]} · İY X iddaa {r[4]} / Volkano {r[5]} | İY {SK[r[0]][0]}-{SK[r[0]][1]}", "TUTTU" if w(r) else "yattı")
    print(f"\nbaşlamış aday {len(A)}, ilk yarı skoru olan {len(B)}, İY berabere {sum(map(w, B))}" + (f" (%{100*sum(map(w, B))/len(B):.0f})" if B else ""))
    for ad, j, v in (("iddaa (vergisiz)", 4, 1), ("Volkano (%12 vergili)", 5, .88)):
        X = [(r[j] - 1) * v if w(r) else -1 for r in B if r[j]]
        if X: m = sum(X) / len(X); s = (sum((x - m) ** 2 for x in X) / len(X)) ** .5; print(f"  {ad}: {len(X)} bahis, {sum(X):+.2f} birim, %{100*m:+.1f}" + (f", z={m/s*len(X)**.5:+.1f}" if s else ""))
    print("Karar 100 maçta: z ≥ 2 ve artı.")


def liste():
    n, nu, L = tara(); print(f"iddaa bülteni {n} maç · 2.5 Üst oranı olan {nu} · Üst ≥ {ESIK:.2f} olan {len(L)}")
    for ko, m, u, x, v in L: print(f"{sa(ko)} {m} | iddaa: Üst {u} · İY X {x or 'yok'} | Volkano: {v}")


def calis():
    while True:
        try: n, nu, L = tara(lambda *a: print(*a, flush=True)); print(sa(time.time()), f"bülten {n} · aday {len(L)}", flush=True)
        except Exception: traceback.print_exc()
        time.sleep(TUR)


def kur():
    liste(); y = "/etc/systemd/system/iy-x.service"
    with open(y, "w") as f: f.write(f"[Unit]\nDescription=iddaa Ust 2.20+ ilk yari X takibi (sadece kayit)\nAfter=network-online.target\n\n[Service]\nWorkingDirectory={KOK}\nExecStart=/usr/bin/python3 -u {KOK}/iy_x.py calis\nRestart=always\nRestartSec=30\n\n[Install]\nWantedBy=multi-user.target\n")
    subprocess.run(["systemctl", "daemon-reload"]); subprocess.run(["systemctl", "enable", "--now", "iy-x"], capture_output=True); time.sleep(5)
    print("servis:", subprocess.run(["systemctl", "is-active", "iy-x"], capture_output=True, text=True).stdout.strip())


if __name__ == "__main__": {"tara": liste, "kur": kur, "rapor": rapor, "calis": calis}[sys.argv[1] if len(sys.argv) > 1 else "tara"]()
