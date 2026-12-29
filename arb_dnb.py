"""30.12 kullanıcı (SADECE OKUR): ARB beraberlikte iade (DNB) seçimlerini doğrudan maç sonucu (MS) oynasaydık?
MS oranı: nowgoal.db volkano_json (aynı maç, Volkano'nun maça ≥5 dk kala son MS oranı). Aynı maçlarda DNB ile yan yana."""
import json, sqlite3, sys
from datetime import datetime, timezone
sys.path.insert(0, "/root/Volkano-Sinyal")
import arb_para as A, uzlasi_basket as UB
c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True)
G = c.execute("SELECT mac, ko, sec, vk, sonuc, h, a FROM gl WHERE pazar='DNB' AND vk IS NOT NULL AND sonuc IS NOT NULL ORDER BY ko").fetchall()
n = len(G); b = sum(g[4] == "iade" for g in G); w = sum(g[4] == "kazandı" for g in G)
print(f"DNB seçim {n}: kazandı {w} · BERABERE {b} (%{100*b/max(n,1):.0f}) · kaybetti {n-w-b}")
N = []
for h, a, ko, vj in sqlite3.connect("file:/root/Volkano-Sinyal/data/nowgoal.db?mode=ro", uri=True).execute("SELECT home, away, kickoff_utc, volkano_json FROM ng_match WHERE volkano_json IS NOT NULL AND kickoff_utc > '2026-12-08'"):
    try:
        k = datetime.fromisoformat(str(ko).replace("Z", "+00:00")); k = k if k.tzinfo else k.replace(tzinfo=timezone.utc); v = json.loads(vj); o = [float(x) for x in v["odds"]]
        N.append((k.timestamp(), [(h or "", a or ""), (v.get("home") or "", v.get("away") or "")], o))
    except Exception: pass
R, yok = [], 0
for mac, ko, sec, vk, son, h, a in G:
    e, d = (A._arb_ad(x) for x in mac.split(" - ", 1)); t = A._ko(ko).timestamp()
    o = UB._bul(e, d, [(p[0], p[1], x[2]) for x in N if abs(x[0] - t) < 3600 for p in x[1]])
    if not o: yok += 1; continue
    R.append((mac, sec, vk, o[0 if sec == "1" else 2], son, f"{h}-{a}"))
print(f"Volkano MS oranı bulunan {len(R)} · bulunamayan {yok}\n")
for m, s, v, o, son, sk in R: print(f"  {m[:36]:36} {s}  iadeli {v:.2f}  MS {o:.2f}  {sk:>5}  {'BERABERE' if son == 'iade' else son}")
if R:
    dn = lambda r, z: 0 if r[4] == "iade" else (r[2] - 1) * (1 - z) if r[4] == "kazandı" else -1
    ms = lambda r, z: (r[3] - 1) * (1 - z) if r[4] == "kazandı" else -1
    print(f"\nAYNI {len(R)} MAÇ, 1'er €      ort.oran    vergisiz    %12 vergili    eski / yeni yarı")
    y = len(R) // 2
    for ad, f, i in (("Beraberlikte iade", dn, 2), ("Doğrudan MS", ms, 3)):
        q = lambda L, z: 100 * sum(f(r, z) for r in L) / len(L) if L else 0
        print(f"  {ad:22}{sum(r[i] for r in R)/len(R):>10.2f}{q(R,0):>+11.1f}%{q(R,.12):>+13.1f}%      {q(R[:y],.12):+.0f}% / {q(R[y:],.12):+.0f}%")
    k = sum(r[4] == "kazandı" for r in R); print(f"  MS tuttu {k}/{len(R)} (%{100*k/len(R):.0f}) · başa baş için gereken %{100*sum(1/(1+(r[3]-1)*.88) for r in R)/len(R):.0f}")
