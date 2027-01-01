"""SX Bet'in gördüğü ihtimale göre iddaa oranı YÜKSEK kalan maç sonuçları (canlı, iki site aynı dosyadan). SADECE OKUR, bahis yok, kayıt yok.
  python3 sx_iddaa.py [saat ileri, varsayılan 14]"""
import calendar, os, re, sqlite3, sys, time, urllib.request
KOK = os.environ.get("K", "/root/Volkano-Sinyal"); os.chdir(KOK); SAAT = float(sys.argv[1]) if len(sys.argv) > 1 else 14; now = time.time(); iso = lambda t: time.strftime("%Y-%m-%dT%H:%M", time.gmtime(t))


def js(mid):
    r = urllib.request.Request(f"https://1x2.goaloo908.com/{mid}.js", headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.nowgoal.net/"}); b = urllib.request.urlopen(r, timeout=25).read().decode("utf-8", "replace"); m = re.search(r"var game=Array\((.*?)\);", b, re.S); S = {}
    for row in re.findall(r'"([^"]*)"', m.group(1)) if m else []:
        f = row.split("|")
        try: o, q = [float(x) for x in f[3:6]], [float(x) for x in f[10:13]]
        except (ValueError, IndexError): continue
        if min(o + q) > 1 and all(.94 < sum(1 / v for v in t) < 1.45 for t in (o, q)): S[f[2]] = (o, q, f[20] if len(f) > 20 else "")
    return S


def once(u):
    try: a = u.split(","); return f"{max(0, int((time.time() - calendar.timegm((int(a[0]), int(a[1].split('-')[0]), int(a[2]), int(a[3]), int(a[4]), 0))) / 60))} dk önce"
    except Exception: return "?"


c = sqlite3.connect("file:data/nowgoal.db?mode=ro", uri=True, timeout=60); M = c.execute("SELECT mid, home, away, kickoff_utc FROM ng_match WHERE kickoff_utc BETWEEN ? AND ? AND home IS NOT NULL AND home<>'' ORDER BY kickoff_utc", (iso(now + 120), iso(now + SAAT * 3600))).fetchall(); c.close()
print(f"önümüzdeki {SAAT:.0f} saatte {len(M)} maç okunuyor (yaklaşık {len(M) / 60 + 1:.0f} dk)...", flush=True); R = []; n = hata = 0
for i, (mid, h, a, ko) in enumerate(M):
    try: S = js(mid)
    except Exception: hata += 1; continue
    finally: time.sleep(.5)
    if i % 50 == 49: print(f"  {i + 1}/{len(M)}", flush=True)
    if "SX Bet" not in S or "iddaa" not in S: continue
    n += 1; (so, sq, su), (io, iq, iu) = S["SX Bet"], S["iddaa"]; t = sum(1 / q for q in sq)
    for j in range(3):
        p = 1 / sq[j] / t; R.append((p * iq[j] - 1, p, j, h, a, calendar.timegm(time.strptime(ko[:16], "%Y-%m-%dT%H:%M")), so[j], sq[j], io[j], iq[j], su, iu, S.get("Pinnacle")))
R.sort(key=lambda r: -r[0]); print(f"SX Bet ve iddaa'nın ikisi de olan {n} maç · okunamayan {hata}")
for bas, L in (("DEĞERLİ: iddaa oranı SX'in gördüğü ihtimalin üstünde", [r for r in R if r[0] >= 0]), ("YAKIN (oynanmaz, sadece bilgi; en çok 5)", [r for r in R if -.05 <= r[0] < 0][:5])):
    print(f"\n{bas}: {len(L)}")
    for d, p, j, h, a, k, so, sq, io, iq, su, iu, P in L:
        print(f"\n  {time.strftime('%d.%m %H:%M', time.gmtime(k + 10800))} {h} - {a}\n   MS {'1X2'[j]} · İDDAA {iq:.2f} (ilk {io:.2f}, {once(iu)}) · SX {so:.2f}->{sq:.2f} (%{100 * (sq / so - 1):+.0f}, {once(su)}) · SX ihtimali %{100 * p:.0f} · değer {100 * d:+.0f}%" + (f" · Pinnacle {P[0][j]:.2f}->{P[1][j]:.2f} ({'düşüşü onaylıyor' if P[1][j] / P[0][j] <= .97 else 'çıkıyor, TERS' if P[1][j] / P[0][j] >= 1.03 else 'sabit'})" if P else ""))
print("\nOynamadan önce iddaa'daki oranı ve tek oynanabiliyor mu (MBS) kontrol et. Aday listesidir.")
