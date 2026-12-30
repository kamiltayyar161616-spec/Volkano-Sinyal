"""30.12 DONDURULMUŞ KURAL (SADECE OKUR): iddaa'nın AÇILIŞ oranı, izlenen diğer büroların en düşük açılışından da en az %5 düşük + büroların ortanca açılışı < 2.00 -> o taraf.
En az 10 büro. Volkano oranı = maç öncesi son kaydımız, %12 vergi. python3 acilis_aday.py -> bugünkü adaylar + 30.12 18:00 sonrası sonuç"""
import json, sqlite3, time
from datetime import datetime, timezone
from statistics import median
c = sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True, timeout=60)
kol = [x[1] for x in c.execute("PRAGMA table_info(ng_match)")]; oj = "odds_json" if "odds_json" in kol else "NULL"
BAS = "2026-12-30T15:00"; now = datetime.now(timezone.utc).isoformat()
def ok(v): return len(v) == 3 and all(v) and min(v) > 1 and .95 <= sum(1 / x for x in v) <= 1.45
def vk3(s):
    try:
        v = json.loads(s)
        if isinstance(v.get("odds"), list): return [float(x) for x in v["odds"][:3]]
        v = v.get("1") if isinstance(v.get("1"), dict) else v; v = v.get("") if isinstance(v.get(""), dict) else v
        return [float(x.get("od") if isinstance(x, dict) else x) for x in (v["1"], v["X"], v["2"])]
    except Exception: return None
def bul(q, a):
    for mid, h, d, ko, o_js, mk, vj, fh, fa in c.execute(f"SELECT mid, home, away, kickoff_utc, {oj}, market_json, volkano_json, ft_h, ft_a FROM ng_match WHERE {q} ORDER BY kickoff_utc", a):
        try:
            of = json.loads(o_js) if o_js else None
            if not (of and of.get("watch")): of = (json.loads(mk) or {}).get("odds") if mk else None
            W = {b: [float(z) for z in (x.get("o") or [])[:3]] for b, x in ((of or {}).get("watch") or {}).items() if x.get("o") and all(x["o"][:3])}
        except Exception: continue
        i = W.pop("iddaa", None); L = [x for x in W.values() if ok(x)]
        yield mid, h, d, ko, i if i and ok(i) else None, L, vk3(vj) if vj else None, fh, fa
def aday(i, L): return [s for s in range(3) if i[s] < min(x[s] for x in L) * .95 and median(x[s] for x in L) < 2] if i and len(L) >= 10 else []
sa = lambda k: datetime.fromtimestamp(datetime.fromisoformat(k.replace("Z", "+00:00")).timestamp() + 10800, timezone.utc).strftime("%d.%m %H:%M")
n = 0; print("== Başlamamış maçlarda adaylar (Türkiye saati) — öneri değil, takip")
for mid, h, d, ko, i, L, v, *_ in bul("kickoff_utc > ?", (now,)):
    n += bool(i and len(L) >= 10)
    for s in aday(i, L): print(f"{sa(ko)} {h} - {d} | {'1X2'[s]} | iddaa açılış {i[s]:.2f} · diğerlerinin en düşüğü {min(x[s] for x in L):.2f} · ortanca {median(x[s] for x in L):.2f} · Volkano {v[s] if v else '-'}")
print(f"(iddaa'sı ve 10+ bürosu olan {n} maça bakıldı)")
for ad, q, a in (("GEÇMİŞ (kural bundan çıktı, sayılmaz)", "ft_h IS NOT NULL AND kickoff_utc < ?", (BAS,)), ("YENİ — asıl sınav", "ft_h IS NOT NULL AND kickoff_utc >= ?", (BAS,))):
    R = []; T = 0; E = 0; N = 0
    for mid, h, d, ko, i, L, v, fh, fa in bul(q, a):
        for s in aday(i, L):
            w = (0 if fh > fa else 1 if fh == fa else 2) == s; N += 1; T += w; E += median(1 / x[s] / sum(1 / y for y in x) for x in L)
            if v and v[s] > 1: R.append((v[s] - 1) * .88 if w else -1)
    m = sum(R) / len(R) if R else 0; sd = (sum((x - m) ** 2 for x in R) / len(R)) ** .5 if R else 0
    print(f"{ad}: {N} maç, tuttu {T} (%{100*T/max(N,1):.0f}, beklenen %{100*E/max(N,1):.0f}) · Volkano {len(R)} bahis vergili %{100*m:+.1f}" + (f" z={m/sd*len(R)**.5:+.1f}" if sd else ""))
