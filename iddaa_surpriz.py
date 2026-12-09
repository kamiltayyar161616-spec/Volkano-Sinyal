"""09.12 — iddaa sürprizi önceden biliyor mu? (SADECE OKUR, sistemi değiştirmez)
Kaynak: İY/MS iddaa–V kaydı (data/iyms_kars/kars.db) — iddaa İY/MS ilk oranı (maçtan 2+ saat önce) ve son 3-7 dk oranı,
        Volkano İY/MS son oranı. 9 İY/MS seçeneğinden MAÇ SONUCU ihtimali çıkarılır (…/1 + …/X + …/2, marjsız).
Sonuç: NowGoal (+7M yedek).
Favori = son oranlara göre 1 ve 2'den ihtimali yüksek olan. SÜRPRİZ = favori kazanamadı (berabere ya da sürpriz taraf kazandı).
Bakılan işaretler:
  A) iddaa maçtan önce sürpriz tarafının ihtimalini artırdı mı (oranını kırdı mı)? ilk → son 5 dk, puan
  B) iddaa son 5 dk'da sürpriz tarafına Volkano'dan yüksek ihtimal veriyor mu (Volkano'dan düşük oran)?
  C) beraberlik (X) için aynısı
  python3 iddaa_surpriz.py            (özet + dünün sürprizleri)
  python3 iddaa_surpriz.py 08.12      (o günün sürprizleri)"""
import json
import sys
from datetime import datetime, timedelta, timezone

import iyms_kars as K
import oto_tahmin as O

S9 = K.S9
TR = timezone(timedelta(hours=3))


def dt(x):
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def ms_p(o):
    """İY/MS 9 oran -> marjsız MS ihtimali {1, X, 2}"""
    if not o or not all(k in o and float(o[k]) > 1 for k in S9):
        return None
    q = {k: 1 / float(o[k]) for k in S9}
    t = sum(q.values())
    return {s: sum(v for k, v in q.items() if k[2] == s) / t for s in ("1", "X", "2")}


def js(x):
    try:
        return json.loads(x) if x else None
    except ValueError:
        return None


def veri():
    c = K.db()
    L = []
    for m, ev, dep, lig, ko, ai, ji, j5, js_, v5 in c.execute(
            "SELECT mid, ev, dep, lig, ko, at_ilk, idd_ilk, idd_son5, idd_son, vk_son5 FROM k"):
        try:
            if (dt(ko) - dt(ai)).total_seconds() < 7200:
                continue
        except (TypeError, ValueError):
            continue
        p0, p1 = ms_p(js(ji)), ms_p(js(j5) or js(js_))
        if not p0 or not p1:
            continue
        L.append({"mid": m, "mac": f"{ev} - {dep}", "lig": lig, "ko": dt(ko), "p0": p0, "p1": p1, "pv": ms_p(js(v5))})
    c.close()
    R = O._sonuclar([str(x["mid"]) for x in L])
    out = []
    for x in L:
        r = R.get(str(x["mid"]))
        if not r or r[0] is None:
            continue
        x["h"], x["a"] = r[0], r[1]
        x["ft"] = "1" if r[0] > r[1] else "2" if r[1] > r[0] else "X"
        fav = "1" if x["p1"]["1"] >= x["p1"]["2"] else "2"
        x["fav"], x["dog"] = fav, ("2" if fav == "1" else "1")
        x["surpriz"] = x["ft"] != fav
        x["d_dog"] = x["p1"][x["dog"]] - x["p0"][x["dog"]]          # iddaa sürpriz tarafının ihtimalini ne kadar değiştirdi
        x["d_x"] = x["p1"]["X"] - x["p0"]["X"]
        x["v_dog"] = (x["p1"][x["dog"]] - x["pv"][x["dog"]]) if x["pv"] else None   # iddaa - Volkano (son 5 dk)
        x["v_x"] = (x["p1"]["X"] - x["pv"]["X"]) if x["pv"] else None
        out.append(x)
    return out


def satir(ad, X, hedef):
    """hedef(x) -> (tuttu mu, beklenen ihtimal)"""
    if not X:
        return
    n = len(X)
    w = sum(1 for x in X if hedef(x)[0])
    bek = sum(hedef(x)[1] for x in X) / n
    fark = 100 * w / n - 100 * bek
    isaret = "🔥" if fark >= 8 and n >= 30 else "↑" if fark >= 4 else "↓" if fark <= -4 else "·"
    print(f"  {isaret} {ad:<40} n {n:>4} · tuttu %{round(100 * w / n):>3} · beklenen %{round(100 * bek):>3} · fark {fark:+5.1f}")


def main():
    L = veri()
    if not L:
        print("Sonuçlanmış maç yok.")
        return
    gunler = sorted({x["ko"].astimezone(TR).strftime("%d.%m") for x in L})
    print(f"\n=== iddaa SÜRPRİZ testi · {len(L)} biten maç ({gunler[0]} – {gunler[-1]}) · sürpriz {sum(x['surpriz'] for x in L)} "
          f"(%{round(100 * sum(x['surpriz'] for x in L) / len(L))}) ===")
    dog = lambda x: (x["ft"] == x["dog"], x["p1"][x["dog"]])
    xx = lambda x: (x["ft"] == "X", x["p1"]["X"])
    fav_kay = lambda x: (x["surpriz"], 1 - x["p1"][x["fav"]])

    print("\nA) iddaa maç öncesi SÜRPRİZ TARAFININ oranını kırdı mı? (ilk → son 5 dk, ihtimal puanı) · hedef: sürpriz taraf kazanır")
    for ad, f in (("sürpriz tarafını 3+ puan SATTI (oran açtı)", lambda x: x["d_dog"] <= -0.03),
                  ("değişim ±3 puan içinde", lambda x: -0.03 < x["d_dog"] < 0.03),
                  ("sürpriz tarafına 3+ puan PARA (oran kırdı)", lambda x: x["d_dog"] >= 0.03),
                  ("sürpriz tarafına 5+ puan PARA", lambda x: x["d_dog"] >= 0.05),
                  ("sürpriz tarafına 8+ puan PARA", lambda x: x["d_dog"] >= 0.08)):
        satir(ad, [x for x in L if f(x)], dog)
    print("   aynı gruplar · hedef: FAVORİ KAZANAMAZ (berabere ya da sürpriz)")
    for ad, f in (("sürpriz tarafına 3+ puan PARA", lambda x: x["d_dog"] >= 0.03),
                  ("sürpriz tarafına 5+ puan PARA", lambda x: x["d_dog"] >= 0.05)):
        satir(ad, [x for x in L if f(x)], fav_kay)

    V = [x for x in L if x["v_dog"] is not None]
    print(f"\nB) son 5 dk iddaa – Volkano ({len(V)} maçta ikisi de var) · iddaa sürpriz tarafına Volkano'dan DÜŞÜK oran veriyor mu?")
    for ad, f in (("iddaa sürprize 3+ puan FAZLA ihtimal veriyor", lambda x: x["v_dog"] >= 0.03),
                  ("iddaa sürprize 5+ puan FAZLA ihtimal veriyor", lambda x: x["v_dog"] >= 0.05),
                  ("fark ±3 puan içinde", lambda x: abs(x["v_dog"]) < 0.03),
                  ("iddaa sürprize 3+ puan AZ ihtimal veriyor", lambda x: x["v_dog"] <= -0.03)):
        satir(ad, [x for x in V if f(x)], dog)
    for ad, f in (("iddaa sürprize 3+ FAZLA · hedef favori kazanamaz", lambda x: x["v_dog"] >= 0.03),):
        satir(ad, [x for x in V if f(x)], fav_kay)

    print("\nC) BERABERLİK · hedef: maç berabere biter")
    for ad, f in (("iddaa X'e 2+ puan PARA (ilk → son)", lambda x: x["d_x"] >= 0.02),
                  ("iddaa X'i 2+ puan SATTI", lambda x: x["d_x"] <= -0.02)):
        satir(ad, [x for x in L if f(x)], xx)
    for ad, f in (("iddaa X'e Volkano'dan 3+ puan FAZLA", lambda x: x["v_x"] is not None and x["v_x"] >= 0.03),
                  ("iddaa X'e Volkano'dan 3+ puan AZ", lambda x: x["v_x"] is not None and x["v_x"] <= -0.03)):
        satir(ad, [x for x in L if f(x)], xx)

    print("\nD) İKİSİ BİRDEN: iddaa sürprize para aldı (3+) VE Volkano'dan fazla ihtimal veriyor (3+)")
    satir("sürpriz taraf kazanır", [x for x in V if x["d_dog"] >= 0.03 and x["v_dog"] >= 0.03], dog)
    satir("favori kazanamaz", [x for x in V if x["d_dog"] >= 0.03 and x["v_dog"] >= 0.03], fav_kay)
    print("🔥 = beklenenden 8+ puan fazla tuttu (30+ maç) · ↑ 4+ fazla · ↓ 4+ az · beklenen = iddaa son oranının ihtimali")

    gun = sys.argv[1] if len(sys.argv) > 1 else (datetime.now(TR) - timedelta(days=1)).strftime("%d.%m")
    G = sorted([x for x in L if x["ko"].astimezone(TR).strftime("%d.%m") == gun and x["surpriz"]], key=lambda x: x["ko"])
    print(f"\n=== {gun} SÜRPRİZLERİ · {len(G)} maç (favori kazanamadı) · iddaa önceden işaret verdi mi? ===")
    for x in G:
        o = lambda p: f"{1 / p:.2f}" if p > 0 else "-"
        vk = f" · iddaa–Volkano {100 * x['v_dog']:+.0f}p" if x["v_dog"] is not None else ""
        isaret = "🚩" if x["d_dog"] >= 0.03 or (x["v_dog"] or 0) >= 0.03 else "  "
        print(f"{isaret} {x['ko'].astimezone(TR).strftime('%H:%M')} {x['mac'][:40]:<40} {x['h']}-{x['a']} · favori {x['fav']} "
              f"(adil {o(x['p1'][x['fav']])}) · sürpriz {x['dog']} adil {o(x['p0'][x['dog']])}→{o(x['p1'][x['dog']])} "
              f"({100 * x['d_dog']:+.0f}p){vk}")
    print("🚩 = iddaa maçtan önce sürpriz tarafına 3+ puan para aldı ya da Volkano'dan 3+ puan fazla ihtimal verdi")


if __name__ == "__main__":
    main()
