"""Volkano'da bir maçın ŞU ANKİ Toplam gol (pazar 18) çizgileri — SADECE OKUR, bahis göndermez.
Kullanım: python3 vk_pazar_bak.py manama"""
import sys, json, sqlite3
sys.path.insert(0, "/root/Volkano-Sinyal"); import vk_canli as K
ara = " ".join(sys.argv[1:]).lower()
rec = None
for l in open(K.KAYIT, encoding="utf-8"):
    try:
        x = json.loads(l)
    except Exception:
        continue
    if ara in x.get("mac", "").lower():
        rec = x
if not rec:
    print("kayıtta yok:", ara); sys.exit()
print("kayıt:", rec.get("mac"), "iid", rec.get("iid"), "sinyal skoru", rec.get("skor"), "durum", rec.get("durum"), "neden", str(rec.get("neden"))[:150])
try:
    c = sqlite3.connect(f"file:{K.UDB}?mode=ro", uri=True)
    print("iddaa son skor:", c.execute("SELECT g1, g2, t FROM skor WHERE iid=? ORDER BY t DESC LIMIT 1", (rec["iid"],)).fetchone())
except Exception as e:
    print("skor okunamadı", e)
g1, g2 = (int(v) for v in rec["skor"].split("-"))
k = dict(rec, g1=g1, g2=g2)
pz, e, m = K._vk_betradar(k)
print("betradar ->", "pazar VAR" if pz else "pazar YOK", "· maç:", (m or {}).get("ev"), "-", (m or {}).get("dep"))
if pz:
    print("pazar türleri:", sorted(pz.keys(), key=lambda s: (len(s), s))[:40])
    t = pz.get("18") or {}
    for bl in sorted(t, key=lambda s: float(s) if s else 0):
        print(f"  Toplam {bl}: " + " ".join(f"{n}={v['od']}" for n, v in t[bl].items()))
