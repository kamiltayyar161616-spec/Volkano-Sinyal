"""Sabit 6 (E) = 32,38,39,40,46,47 sonucu — SADECE OKUR. Eşleşme gerçek 35 sayıdan hesaplanır (DB değerine güvenmeden)."""
import re, subprocess
from collections import Counter
U = re.search(r"postgresql://[^\"' \n]+", open("/root/wingo-oracle/.env").read()).group(0)
E = [32, 38, 39, 40, 46, 47]
PAY = {**{k: 10000 for k in range(1, 7)}, 7: 7500, 8: 5000, 9: 2500, 10: 1000, 11: 500, 12: 300, 13: 200, 14: 150, 15: 100, 16: 90, 17: 80, 18: 70,
       19: 60, 20: 50, 21: 40, 22: 30, 23: 25, 24: 20, 25: 15, 26: 10, 27: 9, 28: 8, 29: 7, 30: 6, 31: 5, 32: 4, 33: 3, 34: 2, 35: 1}


def q(sql):
    r = subprocess.run(["psql", U, "-At", "-F", "|", "-P", "pager=off", "-c", sql], capture_output=True, text=True)
    return r.stdout, r.stderr


zaman = "created_at"
out, err = q("SELECT id, round, created_at, actual_all, certain6e_match FROM predictions WHERE pred_certain6e IS NOT NULL ORDER BY id DESC LIMIT 3000")
if err:
    zaman = None
    out, err = q("SELECT id, round, '', actual_all, certain6e_match FROM predictions WHERE pred_certain6e IS NOT NULL ORDER BY id DESC LIMIT 3000")
# sadece sabit E olanlar: pred_certain6e'yi ayrıca kontrol et
out2, _ = q("SELECT id, pred_certain6e FROM predictions WHERE pred_certain6e IS NOT NULL ORDER BY id DESC LIMIT 3000")
sabit = {int(l.split("|")[0]) for l in out2.splitlines() if l and sorted(int(x) for x in l.split("|")[1].split(",") if x.strip()) == E}

R = []
for l in out.splitlines():
    p = l.split("|")
    if len(p) < 5 or int(p[0]) not in sabit or not p[3]:
        continue
    n = [int(x) for x in p[3].split(",")][:35]
    if len(n) < 35:
        continue
    pos = {x: i + 1 for i, x in enumerate(n)}
    m = sum(x in pos for x in E)
    od = PAY[max(pos[x] for x in E)] if m == 6 else 0
    R.append((int(p[0]), p[1], p[2][:16], m, od, p[4]))
R.sort()
if not R:
    print("sonuçlanmış Sabit E kaydı yok"); raise SystemExit
print(f"ilk Sabit E: round {R[0][1]} {R[0][2]}  ·  son: round {R[-1][1]} {R[-1][2]}  (saat sunucu/UTC olabilir, TR=+3)")
n = len(R); kaz = [r for r in R if r[3] == 6]; top = sum(r[4] for r in R)
print(f"çekiliş {n} · 6/6 {len(kaz)} (%{100*len(kaz)/n:.1f}, rastgele %13.2)")
print(f"1 birim/çekiliş: yatırılan {n} · dönen {top}X · brüt geri dönüş %{100*top/n:.0f}")
net = sum(o - 0.12 * (o - 1) if o > 1 else o for *_, o, _ in R)
print(f"%12 vergi sonrası dönen {net:.1f} · net {net - n:+.1f} birim")
print("eşleşme dağılımı:", dict(sorted(Counter(r[3] for r in R).items(), reverse=True)))
print("kazananlar (round · zaman · X):")
for r in kaz:
    print(f"  {r[1]} · {r[2]} · {r[4]}X")
fark = sum(1 for r in R if r[5] not in ("", None) and r[5].lstrip("-").isdigit() and int(r[5]) >= 0 and int(r[5]) != r[3])
print(f"DB'deki certain6e_match gerçekle uyuşmayan: {fark}/{n}")
