"""İY/MS: kazanacak seçeneği bilebiliyor muyuz? Seçenekleri 1 / 2 / 3'e indirince isabet ne? SADECE OKUR. (isabet odaklı)
(1) iddaa son 5 dk oranlarına göre en olası 1/2/3 seçenek · (2) para hareketiyle düzeltilmiş sıra · (3) Volkano oranlarıyla aynı
(4) NowGoal verisinde İY/MS istatistiği var mı — tablo/kolon taraması."""
import glob, json, sqlite3
from collections import defaultdict
K = "/root/Volkano-Sinyal/data/"
S = sqlite3.connect(f"file:{K}iddaa_skor.db?mode=ro", uri=True)
SON = {i: (ie, idp, e, d) for i, ie, idp, e, d in S.execute("SELECT iid, iy_ev, iy_dep, ev, dep FROM s WHERE ev IS NOT NULL AND iy_ev IS NOT NULL")}


def oku(x):
    try:
        d = json.loads(x) if x else {}
    except Exception:
        return {}
    o = {}
    for k, v in (d.items() if isinstance(d, dict) else []):
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        k = str(k).replace("X", "0").replace(" ", "")
        if v > 1 and len(k) == 3 and k[1] == "/":
            o[k] = v
    return o


ia = lambda h, a: "1" if h > a else "2" if a > h else "0"
c = sqlite3.connect(f"file:{K}iyms_kars/kars.db?mode=ro", uri=True)
G = defaultdict(lambda: [0, 0])
FAV = defaultdict(lambda: [0, 0])
n = 0
for i, il, s5, so, v5 in c.execute("SELECT i, idd_ilk, idd_son5, idd_son, vk_son5 FROM k"):
    g = SON.get(i)
    O, I = oku(s5 or so), oku(il)
    if not g or len(O) < 9:
        continue
    n += 1
    gs = f"{ia(g[0], g[1])}/{ia(g[2], g[3])}"
    sira = sorted(O, key=O.get)
    for k in (1, 2, 3, 4):
        G[f"iddaa en olası {k}"][0] += gs in sira[:k]; G[f"iddaa en olası {k}"][1] += 1
    if I and all(k in I for k in O):            # para: son/ilk oranı en çok düşenler öne (oran × hareket)
        p = sorted(O, key=lambda k: O[k] * (O[k] / I[k]))
        for k in (1, 3):
            G[f"oran×para {k}"][0] += gs in p[:k]; G[f"oran×para {k}"][1] += 1
    V = oku(v5)
    if len(V) >= 9:
        vs = sorted(V, key=V.get)
        for k in (1, 3):
            G[f"Volkano en olası {k}"][0] += gs in vs[:k]; G[f"Volkano en olası {k}"][1] += 1
    fo = O[sira[0]]                              # favorinin oranına göre: favori ne kadar netse ilk 3 ne kadar tutuyor
    b = "a fav <2.5" if fo < 2.5 else "b 2.5-3.5" if fo < 3.5 else "c 3.5-4.5" if fo < 4.5 else "d 4.5+"
    FAV[(b, "ilk1")][0] += gs == sira[0]; FAV[(b, "ilk1")][1] += 1
    FAV[(b, "ilk3")][0] += gs in sira[:3]; FAV[(b, "ilk3")][1] += 1
print(f"İY/MS sonuçlu maç: {n}")
for k, (w, t) in G.items():
    print(f"  {k:<20} {100*w/t:5.1f}%  (n {t})")
print("\nfavori İY/MS oranına göre:")
for k in sorted(FAV):
    w, t = FAV[k]
    print(f"  {k[0]:<12} {k[1]}: {100*w/t:5.1f}%  (n {t})")
print("\n--- NowGoal verisinde İY/MS / dakika istatistiği arıyorum ---")
for f in sorted(glob.glob(K + "**/*.db", recursive=True)):
    if "yedek" in f:
        continue
    try:
        d = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
        for t, sql in d.execute("SELECT name, sql FROM sqlite_master WHERE type='table'"):
            s = (sql or "").lower()
            if ("ng" in t.lower() or "nowgoal" in f.lower()) or any(w in s for w in ("htft", "ht_ft", "wdl", "goal_time", "gol_dk")):
                print(f"  {f.replace(K,'')} · {t} ({d.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]}) · {s[:260]}")
    except Exception:
        pass
