"""TOTO BÜLTEN'de NowGoal numarası bulunamayan maçı arar: iddaa'nın verdiği saatte oynanan maçı NowGoal lig/kupa fikstürlerinden bulur, takım adını doğrular,
ng_match'e tek satır ekler (SAHA'nın 48 saat kala kendi ekleyeceği satırın aynısı). Önce kupalar. Bültene bağlama işini SAHA'nın saatlik Toto turu yapar."""
import json, os, re, sys, time
from datetime import datetime, timedelta, timezone
K = os.environ.get("K", "/root/Volkano-Sinyal"); sys.path.insert(0, K); os.chdir(K)
import nowgoal as ng, toto_iddaa as TI, toto_tab as T
h = json.load(open(T.LISTELER_FILE, encoding="utf-8"))["haftalar"]; now = datetime.now(timezone.utc); A = []
for x in h:
    for m in x.get("maclar", []):
        t = TI._ko_utc((m.get("iddaa") or {}).get("tarih"))
        if not m.get("mid") and t and t > now: A.append((m, t))
print("eşi olmayan:", [(m["ev"], m["dep"], (t + timedelta(hours=3)).strftime("%d.%m %H:%M")) for m, t in A] or "yok")
fz = lambda s: {w for w in re.findall(r"[a-z0-9]{4,}", T._fold(str(s)).lower())}


def dene(mid, m):
    try: ev, dep, lg = ng.js_adlar(ng._odds_js(mid))
    except Exception as e: print("  ", mid, "ad okunamadı", str(e)[:60]); return False
    ok = bool(fz(ev) & (fz(m["ev"]) | fz(TI._ing(m["ev"]))) and fz(dep) & (fz(m["dep"]) | fz(TI._ing(m["dep"])))); print("  ", mid, ev, "-", dep, "|", lg, "✓" if ok else "")
    return (ev, dep) if ok else False


if A:
    c = ng._conn(); L = [tuple(r) for r in c.execute("SELECT lid, path FROM ng_league WHERE path<>''")]; c.close()
    L.sort(key=lambda r: (0 if re.search(r"/c\d+_en", r[1]) else 1, 0 if str(now.year) in r[1] or str(now.year + 1) in r[1] else 1)); print("bakılacak lig/kupa", len(L), flush=True); t0 = time.time(); hata = 0; gor = set()
    for i, (lid, path) in enumerate(L, 1):
        if not A: break
        try: f = {}; ng._lg_matches(json.loads(ng._lg_get(path)), f); hata = 0
        except Exception as e:
            hata += "404" not in str(e)
            if hata >= 10: print("üst üste 10 hata, durdum:", str(e)[:80]); break
            continue
        finally: time.sleep(.4)
        for m, t in list(A):
            for mid, ko in f.items():
                if abs(ko - t) <= timedelta(minutes=5) and mid not in gor:
                    gor.add(mid); ad = dene(mid, m)
                    if ad:
                        c = ng._conn(); c.execute("INSERT OR IGNORE INTO ng_match (mid, kickoff_utc, first_seen, status) VALUES (?,?,?,?)", (mid, ng._iso(ko), ng._iso(now), "new"))
                        c.execute("UPDATE ng_match SET home=COALESCE(NULLIF(home,''),?), away=COALESCE(NULLIF(away,''),?), lid=COALESCE(lid,?) WHERE mid=?", (*ad, lid, mid)); c.commit(); c.close()
                        print("BULUNDU ve eklendi:", mid, *ad); A.remove((m, t)); break
        if i % 100 == 0: print(f"{i}/{len(L)} · {time.time()-t0:.0f} sn", flush=True)
    print("bitti. bulunamayan:", [m["ev"] for m, _ in A] or "yok")
