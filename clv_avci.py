"""29.12 KAPANIŞ ORANI TESTİ (CLV) — Avcı. SADECE OKUR.
Her Avcı bahsinde alınan oran (1xBet / Volkano) ile Pinnacle'ın KAPANIŞ adil oranı (maç başlamadan önceki son kayıt, marjsız) karşılaştırılır.
CLV = alınan oran / kapanış adil oranı − 1. Ortalama CLV sürekli + ise sistem piyasayı gerçekten yeniyor demektir (sonuçları beklemeden).
Ayrıca: Pinnacle sinyalden sonra aynı yönde düşmeye devam etti mi (sinyal anı adil → kapanış adil)."""
import json, sqlite3
from datetime import datetime, timezone
DB = "/root/Volkano-Sinyal/data/avci/avci.db"
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
T = {"1": 0, "X": 1, "2": 2}


def dt(x):
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00")); return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def uc(js):
    try:
        v = json.loads(js)
    except Exception:
        return None
    if isinstance(v, dict):
        v = [v.get("1"), v.get("X"), v.get("2")]
    try:
        v = [float(x) for x in v[:3]]
        return v if all(x > 1 for x in v) else None
    except (TypeError, ValueError):
        return None


def adil(o, j):
    inv = [1 / x for x in o]; return sum(inv) / inv[j]


KO = {m: k for m, k in c.execute("SELECT mid, ko FROM sinyal")}
KO.update({m: k for m, k in c.execute("SELECT mid, ko FROM vk_sinyal") if m not in KO})
SN = {}
for mid, at, pin in c.execute("SELECT mid, at, pin FROM snap ORDER BY mid, at"):
    SN.setdefault(mid, []).append((at, pin))


def kapanis(mid):
    ko = KO.get(mid)
    if not ko:
        return None
    L = [uc(p) for at, p in SN.get(mid, []) if dt(at) < dt(ko)]
    L = [x for x in L if x]
    return L[-1] if L else None


def sinyal_ani(mid, at):
    L = [uc(p) for a, p in SN.get(mid, []) if dt(a) <= dt(at)]
    L = [x for x in L if x]
    return L[-1] if L else None


for ad, tab in (("1xBet", "bahis"), ("Volkano", "vk_bahis")):
    R = c.execute(f"SELECT mid, taraf, at, oran, durum, tutar, getiri FROM {tab}").fetchall()
    X = []
    for mid, taraf, at, oran, durum, tutar, getiri in R:
        k = kapanis(mid); s = sinyal_ani(mid, at)
        if not k or taraf not in T:
            continue
        j = T[taraf]; ka = adil(k, j)
        X.append({"clv": oran / ka - 1, "oran": oran, "devam": (adil(s, j) / ka - 1) if s else None, "durum": durum, "tutar": tutar or 0, "getiri": getiri or 0})
    print(f"\n===== {ad} · bahis {len(R)} · kapanışı bulunan {len(X)}")
    for b, f in (("hepsi", lambda x: True), ("oran < 3.50", lambda x: x["oran"] < 3.5), ("oran ≥ 3.50", lambda x: x["oran"] >= 3.5)):
        Y = [x for x in X if f(x)]
        if not Y:
            continue
        D = [x["devam"] for x in Y if x["devam"] is not None]
        S = [x for x in Y if x["durum"] in ("kazandı", "kaybetti")]
        yat = sum(x["tutar"] for x in S); roi = 100 * sum(x["getiri"] - x["tutar"] for x in S) / yat if yat else 0
        print(f"  {b:12} {len(Y):4} · ort. CLV {100*sum(x['clv'] for x in Y)/len(Y):+.1f}% · kapanışı yenen %{100*sum(x['clv'] > 0 for x in Y)/len(Y):.0f}"
              f" · Pinnacle sinyalden sonra aynı yönde devam ort. {100*sum(D)/len(D) if D else 0:+.1f}% · gerçek ROI {roi:+.1f}% ({len(S)} sonuçlu)")
print("\n(CLV +%3 ve üstü sürekli ise gerçek avantaj; 0 civarı = piyasayla aynı; − = piyasa bizden sonra ters yöne gitti)")
