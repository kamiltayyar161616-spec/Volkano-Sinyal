"""09.12 — 💰 büyük para sinyalini keskinleştirme testi (SADECE OKUR)
Kapanışta yığılan tarafta 10.000 €+ olan sinyaller (fark ≥ 25 puan) iki şeye göre ayrılır:
  A) ORAN HAREKETİ: o tarafın oranı ilk okumadan kapanışa ne yaptı?  düştü (para + oran aynı yön) / yatay / yükseldi (para girdi ama oran açıldı = piyasa parayı yutuyor)
  B) ZAMANLAMA: o taraftaki para 10.000 €'yu maça kaç saat kala geçti?  6 sa+ önce / 1–6 sa / son 1 saat
Kaynak: snap (son 3 gün) + sonuç. ROI Betfair oranıyla, %5 komisyon.
  python3 arb_zaman.py"""
import json
import sqlite3

import arb_para as A


def main():
    c = sqlite3.connect(f"file:{A.DB}?mode=ro", uri=True, timeout=10)
    M = {}
    for mid, pz, t, ko, ev, dep, oj, pj in c.execute("SELECT mid, pazar, t, ko, ev, dep, oran, para FROM snap ORDER BY t"):
        M.setdefault(mid, []).append((t, pz, ko, ev, dep, json.loads(oj), json.loads(pj)))
    SN = {m: (h, a) for m, h, a in c.execute("SELECT mid, h, a FROM sonuc")}
    c.close()
    L = []
    for mid, S in M.items():
        if mid not in SN:
            continue
        k = A._ko(S[0][2])
        if not k:
            continue
        kot = k.timestamp()
        once = [s for s in S if s[0] <= kot + 120]
        if len(once) < 2:
            continue
        t, pz, ko, ev, dep, O, V = once[-1]
        top, R = A.analiz({"oran": O, "para": V})
        z = max(R, key=lambda z: z["fark"])
        para = top * z["pay"]
        if z["fark"] < A.MIN_FARK or para < 10000:
            continue
        sec = z["sec"]
        ilk = once[0][5].get(sec)
        son = O.get(sec)
        if not ilk or not son:
            continue
        hare = (son - ilk) / ilk
        gec = next((s[0] for s in once if s[6].get(sec, 0) >= 10000), t)
        saat = (kot - gec) / 3600
        ok = A.kazandi(pz, sec, *SN[mid])
        if ok is None:
            continue
        L.append({"ok": ok, "oran": son, "hare": hare, "saat": saat, "mac": f"{ev} - {dep}", "pz": A.PAZAR_AD.get(pz, pz), "sec": sec,
                  "para": para, "ilk": ilk})

    def satir(ad, X):
        if not X:
            print(f"  {ad:<42} —"); return
        w = sum(x["ok"] for x in X)
        roi = sum((x["oran"] - 1) * 0.95 if x["ok"] else -1 for x in X) / len(X)
        bek = sum(1 / x["oran"] for x in X) / len(X)
        print(f"  {'✅' if roi >= .35 else '🟡' if roi > 0 else '❌'} {ad:<40} n {len(X):>3} · tuttu %{round(100 * w / len(X)):>3} "
              f"· oranın ihtimali %{round(100 * bek):>3} · ROI {100 * roi:+6.1f}%")

    print(f"\n=== 💰 10.000 €+ kapanış sinyali · {len(L)} sonuçlanmış (son 3 gün) ===")
    satir("HEPSİ", L)
    print("\nA) ORAN HAREKETİ (ilk okuma → kapanış, yığılan tarafın oranı)")
    satir("oran %5+ DÜŞTÜ (para ve oran aynı yön)", [x for x in L if x["hare"] <= -0.05])
    satir("oran %0–5 düştü", [x for x in L if -0.05 < x["hare"] <= 0])
    satir("oran YÜKSELDİ (para girdi, oran açıldı)", [x for x in L if x["hare"] > 0])
    print("\nB) ZAMANLAMA (taraftaki para 10.000 €'yu ne zaman geçti)")
    satir("maça 6 saatten fazla kala", [x for x in L if x["saat"] > 6])
    satir("maça 1–6 saat kala", [x for x in L if 1 < x["saat"] <= 6])
    satir("son 1 saatte", [x for x in L if x["saat"] <= 1])
    print("\nC) İKİSİ BİRDEN")
    satir("oran düştü + son 6 saatte geldi", [x for x in L if x["hare"] <= 0 and x["saat"] <= 6])
    satir("oran yükseldi + erken geldi (6 sa+)", [x for x in L if x["hare"] > 0 and x["saat"] > 6])
    print("\n--- tek tek ---")
    for x in sorted(L, key=lambda x: x["hare"]):
        print(f"  {'✅' if x['ok'] else '❌'} {x['mac'][:34]:<34} {x['pz']:<11} {str(x['sec']):<4} oran {x['ilk']}→{x['oran']} "
              f"({100 * x['hare']:+.0f}%) · {x['para']:,.0f} € · {x['saat']:.1f} sa önce")


if __name__ == "__main__":
    main()
