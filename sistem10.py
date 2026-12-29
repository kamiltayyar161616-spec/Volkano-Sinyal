"""29.12 kullanıcı: bu gece için 10 maçlık sistem kupon denemesi — SADECE OKUR, bahis yok.
Kaynak: NowGoal uzlaşı ihtimali (ng_match.market_json 'p') + Volkano maç öncesi oranı (joe._vk_pazarlar).
Kurallar (kullanıcıya söylendi): başlama 5 dk – 4 saat içinde · beraberlik yok · uzlaşının favori tarafı ·
Volkano oranı 1.35–2.50 · uzlaşı ihtimaline göre en yüksek 10. Liste data/sistem10_<gün>.json'a yazılır (sonra kontrol için).
  python3 sistem10.py   ·   python3 sistem10.py kontrol"""
import json, os, sqlite3, sys, time
from datetime import datetime, timezone, timedelta
sys.path.insert(0, "/root/Volkano-Sinyal")
TR = timezone(timedelta(hours=3))
NG = "/root/Volkano-Sinyal/data/nowgoal.db"
OUT = f"/root/Volkano-Sinyal/data/sistem10_{datetime.now(TR):%Y%m%d}.json"
ALT_O, UST_O, BAS, SON = 1.35, 2.50, 5 * 60, 4 * 3600


def od(x):
    if isinstance(x, dict):
        x = x.get("od", x.get("odd", x.get("v")))
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def ms(pz):
    m = (pz or {}).get("1") or {}
    if "" in m and isinstance(m[""], dict):
        m = m[""]
    return od(m.get("1")), od(m.get("X")), od(m.get("2"))


def ou(pz, L):
    m = ((pz or {}).get("18") or {}).get(L) or ((pz or {}).get("18") or {}).get(str(float(L))) or {}
    return od(m.get("OVER")), od(m.get("UNDER"))


def sec():
    import joe
    now = time.time()
    n = sqlite3.connect(f"file:{NG}?mode=ro", uri=True)
    A = []
    for mid, h, a, ko, mk, lig in n.execute("SELECT mid, home, away, kickoff_utc, market_json, league_ng FROM ng_match WHERE market_json IS NOT NULL AND ft_h IS NULL"):
        try:
            k = datetime.fromisoformat(str(ko).replace("Z", "+00:00"))
            k = k if k.tzinfo else k.replace(tzinfo=timezone.utc)
            t = k.timestamp()
            if not (now + BAS <= t <= now + SON):
                continue
            p = json.loads(mk).get("p")
            if not p or len(p) != 3:
                continue
        except Exception:
            continue
        A.append((mid, h, a, t, p, lig))
    print(f"aralıktaki NowGoal maçı (uzlaşılı) {len(A)}")
    R = []
    for mid, h, a, t, p, lig in A:
        try:
            pz = joe._vk_pazarlar(h, a, t) or {}
            pz = pz[0] if isinstance(pz, tuple) else pz
        except Exception:
            pz = {}
        o1, ox, o2 = ms(pz)
        if not (o1 and o2):
            continue
        j = 0 if p[0] >= p[2] else 2
        o = o1 if j == 0 else o2
        if not (ALT_O <= o <= UST_O):
            continue
        R.append({"mid": mid, "mac": f"{h} - {a}", "lig": lig, "ko": t, "sec": "1" if j == 0 else "2", "p": round(p[j], 3), "vk": o,
                  "vk_ms": [o1, ox, o2], "u15": ou(pz, "1.5"), "u25": ou(pz, "2.5")})
    R.sort(key=lambda r: -r["p"])
    print(f"Volkano'da bulunan + oran {ALT_O}–{UST_O} aday {len(R)}\n")
    S = R[:10]
    for i, r in enumerate(S, 1):
        f = lambda x: f"{x:.2f}" if x else "-"
        print(f"{i:2}. {datetime.fromtimestamp(r['ko'], TR):%H:%M} {r['mac'][:40]:40} [{(r['lig'] or '')[:14]}]")
        print(f"    MS {r['sec']} @{r['vk']} · uzlaşı %{100*r['p']:.0f} (adil {1/r['p']:.2f}) · Volkano 1/X/2 {'/'.join(f(x) for x in r['vk_ms'])}"
              f" · 1.5 Ü/A {f(r['u15'][0])}/{f(r['u15'][1])} · 2.5 Ü/A {f(r['u25'][0])}/{f(r['u25'][1])}")
    if S:
        import math
        print(f"\ntoplam oran (10/10) {math.prod(r['vk'] for r in S):.1f} · 10 maçın hepsinin tutma ihtimali (uzlaşıya göre) %{100*math.prod(r['p'] for r in S):.1f}"
              f" · ort. ihtimal %{100*sum(r['p'] for r in S)/len(S):.0f}")
        json.dump({"t": int(time.time()), "liste": S, "yedek": R[10:15]}, open(OUT, "w"), ensure_ascii=False)
        print("kaydedildi:", OUT)
        if len(R) > 10:
            print("\nyedekler:", " · ".join(f"{r['mac'][:28]} {r['sec']}@{r['vk']} %{100*r['p']:.0f}" for r in R[10:15]))


def kontrol():
    L = json.load(open(OUT))["liste"]
    n = sqlite3.connect(f"file:{NG}?mode=ro", uri=True)
    w = 0
    for r in L:
        x = n.execute("SELECT ft_h, ft_a FROM ng_match WHERE mid=?", (r["mid"],)).fetchone()
        s = "-" if not x or x[0] is None else ("✅" if (x[0] > x[1]) == (r["sec"] == "1") and x[0] != x[1] else "❌")
        w += s == "✅"
        print(f"{s} {r['mac'][:40]:40} MS {r['sec']} @{r['vk']} · skor {x[0] if x else '-'}-{x[1] if x else '-'}")
    print("tutan", w, "/", len(L))


if __name__ == "__main__":
    kontrol() if len(sys.argv) > 1 and sys.argv[1] == "kontrol" else sec()
