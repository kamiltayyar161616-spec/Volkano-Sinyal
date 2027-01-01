"""SX Bet düşürdü, Volkano hâlâ yüksek: yaklaşan maçlarda ikisini AYNI ANDA canlı çekip karşılaştırır. SADECE OKUR, bahis yok, kayıt yok.
  python3 sx_bul.py [saat kadar ileri, varsayılan 12] [en az düşüş %, varsayılan 5]"""
import calendar, json, os, re, sqlite3, sys, time, urllib.request
KOK = os.environ.get("K", "/root/Volkano-Sinyal"); sys.path.insert(0, KOK); os.chdir(KOK)
SAAT = float(sys.argv[1]) if len(sys.argv) > 1 else 12; DUS = float(sys.argv[2]) / 100 if len(sys.argv) > 2 else .05; now = time.time(); VERGI = .12
iso = lambda t: time.strftime("%Y-%m-%dT%H:%M", time.gmtime(t))


def js(mid):
    r = urllib.request.Request(f"https://1x2.goaloo908.com/{mid}.js", headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.nowgoal.net/"}); b = urllib.request.urlopen(r, timeout=25).read().decode("utf-8", "replace"); m = re.search(r"var game=Array\((.*?)\);", b, re.S); S = {}
    for row in re.findall(r'"([^"]*)"', m.group(1)) if m else []:
        f = row.split("|")
        try: S[f[2]] = ([float(x) for x in f[3:6]], [float(x) for x in f[10:13]], f[20])
        except (ValueError, IndexError): continue
    return S


def once(u):
    """'2027,01-1,01,07,05,00' (GMT) -> kaç dakika önce"""
    try: a = u.split(","); return max(0, int((time.time() - calendar.timegm((int(a[0]), int(a[1].split("-")[0]), int(a[2]), int(a[3]), int(a[4]), 0))) / 60))
    except Exception: return None


c = sqlite3.connect("file:data/nowgoal.db?mode=ro", uri=True, timeout=60); M = c.execute("SELECT mid, home, away, kickoff_utc, league_ng FROM ng_match WHERE kickoff_utc BETWEEN ? AND ? AND home IS NOT NULL AND home<>'' AND volkano_json IS NOT NULL ORDER BY kickoff_utc", (iso(now + 120), iso(now + SAAT * 3600))).fetchall(); c.close()
print(f"önümüzdeki {SAAT:.0f} saatte Volkano'da olan {len(M)} maç, SX Bet oranları çekiliyor (yaklaşık {len(M) * 1.2 / 60:.0f}-{len(M) * 2 / 60 + 1:.0f} dk)...", flush=True)
if not M: sys.exit()
from acilis_oran import volkano
n_sx = hata = 0; ADAY = []
for i, (mid, h, a, ko, lig) in enumerate(M):
    try: S = js(mid)
    except Exception: hata += 1; continue
    finally: time.sleep(.5)
    x = S.get("SX Bet")
    if not x or min(x[0] + x[1]) <= 1 or not all(.94 < sum(1 / v for v in t) < 1.45 for t in x[:2]): continue
    n_sx += 1; d = [q / o - 1 for o, q in zip(*x[:2])]
    if min(d) <= -DUS: ADAY.append((mid, h, a, ko, lig, x, d, S))
    if i % 40 == 39: print(f"  {i + 1}/{len(M)}", flush=True)
print(f"SX Bet oranı olan {n_sx} maç · SX'in en az %{100 * DUS:.0f} düşürdüğü {len(ADAY)} maç · okunamayan {hata}", flush=True); R, yok = [], 0
for mid, h, a, ko, lig, x, d, S in ADAY:
    k = calendar.timegm(time.strptime(ko[:16], "%Y-%m-%dT%H:%M"))
    try: V = volkano(h, a, k)
    except Exception: V = None
    if not V or not all(V.get(t) for t in "1X2"): yok += 1; continue
    try: y = js(mid).get("SX Bet") or x                                # Volkano ile aynı anda olsun diye SX bir daha
    except Exception: y = x
    P = [1 / q for q in y[1]]; P = [p / sum(P) for p in P]
    for j, t in enumerate("1X2"):
        dj = y[1][j] / y[0][j] - 1; v = V[t]
        if dj <= -DUS: R.append((v / y[1][j], P[j] * (1 + (v - 1) * (1 - VERGI)) - 1, dj, k, h, a, lig, t, y[0][j], y[1][j], v, P[j], once(y[2]), {b: S[b] for b in ("Pinnacle", "iddaa") if b in S}))
R.sort(key=lambda r: -r[0]); yuk = [r for r in R if r[0] >= 1]; print(f"Volkano'da canlı bulunamayan {yok} maç\n\nSX DÜŞTÜ, VOLKANO HÂLÂ YÜKSEK: {len(yuk)} oran (toplam düşen {len(R)})")
for o, kar, dj, k, h, a, lig, t, so, sc, v, p, dk, B in yuk or R[:5]:
    w = "" if yuk else "(Volkano daha düşük) "; yil = "★★ " if dj <= -.2 and o >= 1.1 else "★ " if kar >= .05 else ""
    print(f"\n{yil}{w}{time.strftime('%d.%m %H:%M', time.gmtime(k + 10800))} {h} - {a} ({lig or '-'})\n  MS {t}: SX {so:.2f} -> {sc:.2f} (%{-100 * dj:.0f} düştü{'' if dk is None else f', son değişim {dk} dk önce'}) · VOLKANO {v:.2f} (SX'ten %{100 * (o - 1):.0f} yüksek)\n  SX'e göre ihtimal %{100 * p:.0f} · doğruysa vergiden sonra beklenen {100 * kar:+.0f}%" + "".join(f" · {b} {x[0]['1X2'.index(t)]:.2f}->{x[1]['1X2'.index(t)]:.2f}" for b, x in B.items()))
print("\n★★ = SX en az %20 düşmüş ve Volkano en az %10 yüksek · ★ = SX'e göre vergiden sonra en az %5 değer. Aday listesidir, sanal denenmeli.")
