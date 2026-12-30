"""SADECE OKUR. Volkano canlı basket toplam okumamız taze mi?  python3 /root/vk_taze.py Mobis
90 sn boyunca 5 sn'de bir okur; aynı anda uygulamadaki Totals ekranı ile karşılaştırılır."""
import json, sys, time
sys.path.insert(0, "/root/Volkano-Sinyal")
import iyms_kars as IK, uzlasi_basket as UB
ara = (sys.argv[1] if len(sys.argv) > 1 else "").lower()
v, _ = IK._vk_fx()
F = (v.get("Offer/GetFixtures", [("sportId", 2), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
f = next((x for x in F if ara and ara in json.dumps(x, ensure_ascii=False).lower()), None)
if not f:
    print(f"canlıda '{ara}' yok. Canlı maçlar:"); [print("  ", x.get("n") or x.get("en") or [p.get("n") for p in x.get("p") or [] if isinstance(p, dict)]) for x in F]; sys.exit()
ham = 0
for i in range(18):
    t0 = time.time()
    try:
        d = v.get("Offer/GetEventMarkets", [("eventIds", f.get("ai")), ("dpId", v.DP_ID)])
        e = d[0] if isinstance(d, list) and d else (d or {})
        S = []
        for pz in e.get("m", []) or []:
            if str(pz.get("id")) not in ("225", "18"):
                continue
            T = {}
            for b in pz.get("b", []) or []:
                n = str(b.get("n") or b.get("id") or "").upper()
                try:
                    T.setdefault(float(b["bl"]), {})["U" if n.startswith(("OVER", "+")) else "A"] = float(b["od"])
                except (KeyError, TypeError, ValueError):
                    pass
            if not ham:
                ham = 1
                print("ham pazar:", {k: x for k, x in pz.items() if k != "b"}, "\nham seçim:", (pz.get("b") or [None])[0], "\nham maç:", {k: x for k, x in e.items() if k != "m" and not isinstance(x, (list, dict))})
            P = [(L, x["U"], x["A"]) for L, x in T.items() if len(x) == 2]
            if P:
                a = min(P, key=lambda p: abs(p[1] - p[2]))
                S.append(f"pazar {pz['id']}: ana {a[0]:g} (Alt {a[2]:.2f} / Üst {a[1]:.2f}) · gerçek {UB.medyan(P)} · {len(P)} çizgi")
        print(time.strftime("%H:%M:%S", time.gmtime(t0 + 10800)), f"({time.time()-t0:.1f} sn)", " | ".join(S) or "toplam pazarı yok/kilitli", flush=True)
    except Exception as ex:
        print("hata", repr(ex)[:120])
    time.sleep(max(0, 5 - (time.time() - t0)))
