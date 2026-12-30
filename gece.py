"""Gece/akşam maçları: iddaa ilk oran -> şimdiki oran; geçmişte favori oranı BİREBİR aynı değişimi (açılış->kapanış) yaşamış maçlar (izlenen bütün bürolar, maç başına 1) ne bitmiş.
+ 1.5 / 2.5 alt-üst ve Volkano oranları. SADECE OKUR, bahis yok.   python3 gece.py 09:00   (o saate kadar başlayacak maçlar)"""
import json, os, sqlite3, sys, time, urllib.request
from collections import Counter
KOK = os.environ.get("K", "/root/Volkano-Sinyal"); sys.path.insert(0, KOK); os.chdir(KOK); K = KOK + "/data"
s = sys.argv[1] if len(sys.argv) > 1 else "09:00"; now = time.time(); g = (now + 10800) // 86400 * 86400 - 10800; bit = g + int(s[:2]) * 3600 + int(s[3:]) * 60; bit += 86400 * (bit < now)
ro = lambda p: sqlite3.connect(f"file:{K}/{p}?mode=ro", uri=True, timeout=60); f = lambda v: f"{v:.2f}" if v else "-"
def oku(ms):
    o, A = None, {}
    for st, sov, d in ms:
        if st == 1 and all(d.get(x) for x in "102"): o = [d["1"], d["0"], d["2"]]
        if st == 101 and str(sov) in ("1.5", "2.5"): A[str(sov)] = (d.get("alt"), d.get("üst"))
    return o, A
r = urllib.request.Request("https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=0&version=0", headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
E = json.loads(urllib.request.urlopen(r, timeout=30).read())["data"]["events"]; M = []; c = ro("iddaa_yuzde.db")
for e in E:
    k = float(e.get("d") or 0); k = k / 1000 if k > 1e12 else k
    if e.get("sid") != 1 or not e.get("an") or not now < k <= bit: continue
    o, A = oku([(m.get("st"), m.get("sov"), {str(q.get("n")).lower(): q.get("odd") for q in m.get("o", [])}) for m in e.get("m", [])]); ilk = None
    for (js,) in c.execute("SELECT js FROM snap WHERE iid=? ORDER BY t", (e["i"],)):
        ilk = oku([(x[0], x[1], {str(v[0]).lower(): v[1] for v in x[2].values()}) for x in json.loads(js).values()])[0]
        if ilk: break
    if o: M.append((k, e["hn"], e["an"], ilk, o, A))
print(f"{s}'a kadar {len(M)} maç")
if not M: sys.exit()
n = ro("nowgoal.db"); kol = {x[1] for x in n.execute("PRAGMA table_info(ng_match)")}; oj = "odds_json" if "odds_json" in kol else "NULL"
ISTE = {}                                                             # (yön, açılış, şimdi) -> {mid: (h, a, beklenen)}
for m in M:
    if m[3]: t = 0 if m[4][0] <= m[4][2] else 2; ISTE[(t, round(m[3][t], 2), round(m[4][t], 2))] = {}
for mid, o_js, mk, h, a in n.execute(f"SELECT mid, {oj}, market_json, ft_h, ft_a FROM ng_match WHERE ft_h IS NOT NULL AND ft_a IS NOT NULL"):
    try:
        of = json.loads(o_js) if o_js else None
        if not (of and of.get("watch")): of = (json.loads(mk) or {}).get("odds") if mk else None
        for x in ((of or {}).get("watch") or {}).values():
            o, q = x.get("o"), x.get("c")
            if not o or not q or not all(q[:3]): continue
            for t in (0, 2):
                if not o[t]: continue
                G = ISTE.get((t, round(float(o[t]), 2), round(float(q[t]), 2)))
                if G is not None and mid not in G: z = [1 / float(v) for v in q[:3]]; G[mid] = (h, a, [v / sum(z) for v in z])
    except (KeyError, TypeError, ValueError): continue
try: from acilis_oran import volkano
except Exception as ex: volkano = None; print("Volkano okunamıyor:", str(ex)[:60])
for k, ev, dep, ilk, o, A in sorted(M):
    print(f"\n{time.strftime('%H:%M', time.gmtime(k + 10800))} {ev} - {dep}\n  iddaa {' / '.join(map(f, o))}" + (f"  (ilk {' / '.join(map(f, ilk))})" if ilk else "") + "".join(f" · {z} A {f(A[z][0])} Ü {f(A[z][1])}" for z in ("1.5", "2.5") if z in A))
    try: V = volkano(ev, dep, k) if volkano else None
    except Exception as ex: V = None
    print("  Volkano " + (f"{' / '.join(f(V.get(x)) for x in '1X2')} · 1.5 A {f(V.get('A1.5'))} Ü {f(V.get('U1.5'))} · 2.5 A {f(V.get('A2.5'))} Ü {f(V.get('U2.5'))}" if V else "yok"))
    if not ilk: print("  ilk oran kaydı yok"); continue
    t = 0 if o[0] <= o[2] else 2; G = list(ISTE[(t, round(ilk[t], 2), round(o[t], 2))].values()); N = len(G)
    if not N: print(f"  birebir {'1X2'[t]} {f(ilk[t])}->{f(o[t])}: geçmişte yok"); continue
    d = [sum(h > a for h, a, _ in G), sum(h == a for h, a, _ in G), sum(h < a for h, a, _ in G)]; b = [sum(p[j] for *_, p in G) for j in range(3)]
    print(f"  birebir {'1X2'[t]} {f(ilk[t])}->{f(o[t])}: {N} maç · 1/X/2 {'/'.join(map(str, d))} · beklenen {'/'.join(f'{x:.0f}' for x in b)} · 1.5 Üst {sum(h + a > 1 for h, a, _ in G)} · 2.5 Üst {sum(h + a > 2 for h, a, _ in G)}"
          + (" · hiç gelmemiş: " + " ".join("1X2"[j] for j in range(3) if not d[j]) if N >= 10 and 0 in d else "") + (" · AZ MAÇ" if N < 10 else ""))
