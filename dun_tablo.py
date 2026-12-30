"""Bir günün maçları: iddaa açılış oranının birebir aynısıyla (1, X, 2 ayrı ayrı) DAHA ÖNCE oynanan maçlar ne demişti, maç ne bitti — SADECE OKUR.
python3 dun_tablo.py 2026-12-30"""
import json, os, sqlite3, sys
from datetime import datetime, timedelta, timezone
K = os.environ.get("KD", "/root/Volkano-Sinyal/data"); g = sys.argv[1] if len(sys.argv) > 1 else "2026-12-30"; b0 = datetime.fromisoformat(g).replace(tzinfo=timezone(timedelta(hours=3))); b1 = b0 + timedelta(hours=26)
c = sqlite3.connect(f"file:{K}/nowgoal.db?mode=ro", uri=True, timeout=60); E, B = [], []; bos = 0
kol = {r[1] for r in c.execute("PRAGMA table_info(ng_match)")}; oj = "odds_json" if "odds_json" in kol else "NULL"
for h, a, k, o_js, mk, fh, fa in c.execute(f"SELECT home, away, kickoff_utc, {oj}, market_json, ft_h, ft_a FROM ng_match WHERE kickoff_utc IS NOT NULL"):
    try:
        t = datetime.fromisoformat(k.replace("Z", "+00:00")); t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
        if t >= b1: continue
        of = json.loads(o_js) if o_js else None
        if not (of and of.get("watch")): of = (json.loads(mk) or {}).get("odds") if mk else None
        o = [round(float(x), 2) for x in ((of or {}).get("watch") or {})["iddaa"]["o"][:3]]
        if len(o) != 3 or min(o) <= 1: continue
    except (KeyError, TypeError, ValueError): continue
    if fh is None or fa is None: bos += t >= b0; continue
    r = 0 if fh > fa else 1 if fh == fa else 2; (B if t >= b0 else E).append((t, h, a, o, r, f"{fh}-{fa}"))
print(f"geçmiş {len(E)} maç · {g}: sonuçlu {len(B)}, sonucu bekleyen {bos}"); say = [0, 0, 0]; sf = [0, 0, 0]
for t, h, a, o, r, s in sorted(B, key=lambda x: x[0]):
    Z = []
    for i in range(3):
        d = [sum(1 for x in E if x[3][i] == o[i] and x[4] == j) for j in range(3)]; n = sum(d)
        if n >= 10: Z.append((i, n, d))
    if not Z: continue
    f = o.index(min(o)); y = next((z for z in Z if z[0] == f), None); ek = ""
    if y:
        m = max(range(3), key=lambda j: y[2][j]); say[0] += 1; say[1] += m == r; say[2] += f == r; ek = f"→ {'1X2'[m]} {'TUTTU' if m == r else 'olmadı'}"
    H = {j for _, n, d in Z for j in range(3) if d[j] == 0}
    for j in H: sf[0] += 1; sf[1] += r == j
    print(f"\n{(t + timedelta(hours=3)):%H:%M} {h} - {a}  {s} ({'1X2'[r]}) {ek}\n   " + " · ".join(f"{'1X2'[i]}={o[i]:.2f}: {n} maç 1:{d[0]} X:{d[1]} 2:{d[2]}" for i, n, d in Z) + (f"\n   HİÇ GELMEMİŞ: {' '.join('1X2'[j] for j in sorted(H))}" + (" → yine geldi" if r in H else " → gelmedi") if H else ""))
print(f"\nÖZET: favori oranına göre en sık sonuç {say[1]}/{say[0]} tuttu · düz favori {say[2]}/{say[0]} tuttu · 'hiç gelmemiş' denen {sf[0]} sonuçtan {sf[1]} tanesi geldi")
