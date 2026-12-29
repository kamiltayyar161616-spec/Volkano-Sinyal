"""29.12 kullanıcı: 10 maçlık SÜRPRİZ (yüksek oran) listesi, tekli/sistem 1 — SADECE OKUR, bahis yok.
Kurallar (kullanıcıya söylendi): başlama 5 dk – 4 saat · beraberlik yok · Volkano oranı 2.50–6.00 olan taraf (1 ya da 2) ·
sıralama: Volkano oranı × uzlaşı ihtimali (beklenen getiri) en yüksek 10. data/surpriz10_<gün>.json
  python3 surpriz10.py  ·  python3 surpriz10.py kontrol"""
import json, sqlite3, sys, time
from datetime import datetime, timezone, timedelta
sys.path.insert(0, "/root/Volkano-Sinyal")
import sistem10 as S
TR = timezone(timedelta(hours=3))
OUT = f"/root/Volkano-Sinyal/data/surpriz10_{datetime.now(TR):%Y%m%d}.json"
ALT_O, UST_O = 2.50, 6.00


def sec():
    import joe
    now = time.time()
    n = sqlite3.connect(f"file:{S.NG}?mode=ro", uri=True)
    R = []
    for mid, h, a, ko, mk, lig in n.execute("SELECT mid, home, away, kickoff_utc, market_json, league_ng FROM ng_match WHERE market_json IS NOT NULL AND ft_h IS NULL"):
        try:
            k = datetime.fromisoformat(str(ko).replace("Z", "+00:00")); k = k if k.tzinfo else k.replace(tzinfo=timezone.utc)
            t = k.timestamp()
            if not (now + S.BAS <= t <= now + S.SON):
                continue
            p = json.loads(mk).get("p")
            if not p or len(p) != 3:
                continue
            pz = joe._vk_pazarlar(h, a, t) or {}
            pz = pz[0] if isinstance(pz, tuple) else pz
        except Exception:
            continue
        o1, ox, o2 = S.ms(pz)
        for j, o in ((0, o1), (2, o2)):
            if o and ALT_O <= o <= UST_O and p[j] > 0:
                R.append({"mid": mid, "mac": f"{h} - {a}", "lig": lig, "ko": t, "sec": "1" if j == 0 else "2", "p": round(p[j], 3), "vk": o, "deger": round(o * p[j], 3)})
    R.sort(key=lambda r: -r["deger"])
    print(f"aday {len(R)} (oran {ALT_O}–{UST_O})\n")
    L = R[:10]
    for i, r in enumerate(L, 1):
        print(f"{i:2}. {datetime.fromtimestamp(r['ko'], TR):%H:%M} {r['mac'][:40]:40} · MS {r['sec']} @{r['vk']} · uzlaşı %{100*r['p']:.0f} (adil {1/r['p']:.2f}) · değer {r['deger']:.2f}")
    if L:
        print(f"\nbeklenen tutan ~{sum(r['p'] for r in L):.1f} / 10 · 10 tekli 1'er birim beklenen getiri {sum(r['deger'] for r in L):.2f} birim (yatırılan 10)")
        json.dump({"t": int(time.time()), "liste": L}, open(OUT, "w"), ensure_ascii=False)


def kontrol():
    L = json.load(open(OUT))["liste"]
    n = sqlite3.connect(f"file:{S.NG}?mode=ro", uri=True)
    g = 0
    for r in L:
        x = n.execute("SELECT ft_h, ft_a FROM ng_match WHERE mid=?", (r["mid"],)).fetchone()
        ok = x and x[0] is not None and x[0] != x[1] and (x[0] > x[1]) == (r["sec"] == "1")
        g += r["vk"] if ok else 0
        print(f"{'✅' if ok else ('-' if not x or x[0] is None else '❌')} {r['mac'][:40]:40} MS {r['sec']} @{r['vk']} · skor {x[0] if x else '-'}-{x[1] if x else '-'}")
    print(f"getiri {g:.2f} / 10 birim")


if __name__ == "__main__":
    kontrol() if len(sys.argv) > 1 and sys.argv[1] == "kontrol" else sec()
