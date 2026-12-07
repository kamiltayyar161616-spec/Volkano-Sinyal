"""BasketOracle karnesi (SADECE OKUR, hiçbir şeye yazmaz).
Bitmiş maçlarda modelin tahminini (maç öncesi takım geçmişiyle) yeniden hesaplar, gerçek skor ve 1xBet çizgileriyle karşılaştırır.
Kullanım: python3 bk_karne.py /root/sofa-proxy [gün=7]"""
import datetime
import glob
import json
import os
import sys

KOK = sys.argv[1] if len(sys.argv) > 1 else "/root/sofa-proxy"
GUN = int(sys.argv[2]) if len(sys.argv) > 2 else 7
sys.path.insert(0, KOK)
import value_hunting_basket as vh  # noqa: E402

KLASOR = os.environ.get("BASKET_CACHE", os.path.join(KOK, "ng_cache"))
TR = datetime.timedelta(hours=3)
sinir = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=GUN)


def satir(r, tid):
    if r.get("h") is None or r.get("a") is None or tid not in (r["home_id"], r["away_id"]):
        return None
    ev = tid == r["home_id"]
    sc, co = (r["h"], r["a"]) if ev else (r["a"], r["h"])
    isc, ico = ((r.get("ht_h"), r.get("ht_a")) if ev else (r.get("ht_a"), r.get("ht_h")))
    return {"scored": sc, "conceded": co, "iy_scored": isc or 0, "iy_conceded": ico or 0,
            "total": r["h"] + r["a"], "is_home": ev, "win": sc > co}


def ko_al(an):
    if an.get("ko_x"):
        return datetime.datetime.fromtimestamp(an["ko_x"], datetime.timezone.utc)
    return datetime.datetime.fromisoformat(an["ko"]) if an.get("ko") else None


def gecmis(an, rows, tid, ko):
    out = []
    for r in rows:
        # sızıntı koruması: maçın kendisi ya da sonrası geçmişe girmesin
        if {r["home_id"], r["away_id"]} == {an["home_id"], an["away_id"]} and \
                sorted((r["h"], r["a"])) == sorted((an["h"], an["a"])):
            continue
        t = (r.get("t") or "")[:10]
        if t and ko and t >= (ko + TR).strftime("%Y-%m-%d") and len(t) == 10 and t[4] == "-":
            continue
        x = satir(r, tid)
        if x:
            out.append(x)
    return out[:12]


S = {"n": 0, "ms": 0, "xb_n": 0, "xb_ms": 0, "ayni": 0, "ayni_ok": 0, "ters": 0, "ters_model": 0,
     "ah_n": 0, "ah_ok": 0, "ou_n": 0, "ou_ok": 0, "mae_m": 0.0, "mae_x": 0.0, "mae_n": 0, "veri_yok": 0, "oran_yok": 0}
G = {}  # güven aralığı
H = {}  # handikap fark aralığı
O = {}  # A/Ü fark aralığı
lig = {}
for f in glob.glob(os.path.join(KLASOR, "*.json")):
    try:
        an = json.load(open(f))
    except Exception:
        continue
    if an.get("state") != -1 or an.get("h") is None or an.get("a") is None or not an.get("home_id"):
        continue
    ko = ko_al(an)
    if not ko or ko < sinir:
        continue
    hm = gecmis(an, an.get("v1", []), an["home_id"], ko)
    am = gecmis(an, an.get("v2", []), an["away_id"], ko)
    if not hm or not am:
        S["veri_yok"] += 1
        continue
    r = vh.run_value_hunting(hm[:6], [m for m in hm if m["is_home"]][:6], am[:6], [m for m in am if not m["is_home"]][:6])
    if not r.get("exp_total"):
        S["veri_yok"] += 1
        continue
    h, a = an["h"], an["a"]
    gercek = "1" if h > a else "2"
    ok = r["prediction"] == gercek
    S["n"] += 1
    S["ms"] += ok
    b = (r["confidence"] // 10) * 10
    g = G.setdefault(b, [0, 0]); g[0] += 1; g[1] += ok
    L = lig.setdefault(an.get("lig") or "?", [0, 0]); L[0] += 1; L[1] += ok
    xb = an.get("xb") or {}
    oh, oa = xb.get("odd_home"), xb.get("odd_away")
    if oh and oa:
        S["xb_n"] += 1
        fav = "1" if oh <= oa else "2"
        S["xb_ms"] += fav == gercek
        if fav == r["prediction"]:
            S["ayni"] += 1; S["ayni_ok"] += ok
        else:
            S["ters"] += 1; S["ters_model"] += ok
    else:
        S["oran_yok"] += 1
    al = xb.get("ah_line")
    if al is not None:
        fark = (h - a) + al                        # ev handikaplı fark
        if fark != 0:
            model_ev = r["spread"] + al > 0        # model: ev kapatır mı
            dogru = model_ev == (fark > 0)
            S["ah_n"] += 1; S["ah_ok"] += dogru
            k = min(int(abs(r["spread"] + al) // 3) * 3, 9)
            q = H.setdefault(k, [0, 0]); q[0] += 1; q[1] += dogru
    om = xb.get("ou_lines_market") or []
    ol = om[0]["line"] if om else None
    if ol:
        top = h + a
        if top != ol:
            ust = r["exp_total"] > ol
            dogru = ust == (top > ol)
            S["ou_n"] += 1; S["ou_ok"] += dogru
            k = min(int(abs(r["exp_total"] - ol) // 4) * 4, 12)
            q = O.setdefault(k, [0, 0]); q[0] += 1; q[1] += dogru
        S["mae_m"] += abs(r["exp_total"] - top); S["mae_x"] += abs(ol - top); S["mae_n"] += 1


def yuz(a, b):
    return f"%{100 * a / b:.0f} ({a}/{b})" if b else "-"


print(f"=== BasketOracle karnesi · son {GUN} gün · bitmiş maç: {S['n']} (geçmiş verisi yok: {S['veri_yok']}, 1xBet oranı yok: {S['oran_yok']}) ===")
print("MS kazanan  model:", yuz(S["ms"], S["n"]), "| 1xBet favorisi:", yuz(S["xb_ms"], S["xb_n"]))
print("  model=1xBet aynı taraf:", yuz(S["ayni_ok"], S["ayni"]), "| ters taraf (model haklı):", yuz(S["ters_model"], S["ters"]))
print("  güvene göre:", " | ".join(f"{k}-{k + 9}: {yuz(v[1], v[0])}" for k, v in sorted(G.items())))
print("Handikap (1xBet çizgisi, model tarafı):", yuz(S["ah_ok"], S["ah_n"]))
print("  model-çizgi farkına göre:", " | ".join(f"{k}+ sayı: {yuz(v[1], v[0])}" for k, v in sorted(H.items())))
print("Alt/Üst (1xBet çizgisi, model tarafı):", yuz(S["ou_ok"], S["ou_n"]))
print("  model-çizgi farkına göre:", " | ".join(f"{k}+ sayı: {yuz(v[1], v[0])}" for k, v in sorted(O.items())))
if S["mae_n"]:
    print(f"Toplam sayı ort. hata  model: {S['mae_m'] / S['mae_n']:.1f} | 1xBet çizgisi: {S['mae_x'] / S['mae_n']:.1f}  ({S['mae_n']} maç)")
en = sorted(lig.items(), key=lambda x: -x[1][0])[:8]
print("Lig (en çok maç):", " | ".join(f"{k[:22]}: {yuz(v[1], v[0])}" for k, v in en))
