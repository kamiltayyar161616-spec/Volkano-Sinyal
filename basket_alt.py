"""BASKET ALT (02.01 kullanıcı: "gerçek para yok, sanal kuponlar, kasa 100 €, SAHA'ya sekme"). SADECE OKUR: basket.db (basket-bot yazar). Bahis yok.
Kural (02.01'de sabitlendi): canlı Ucuz Alt sinyali (maç ya da takım toplamı), çeyrekte İLK sinyal. Sinyal çizgisinin +3..+6 sayı üstünde Volkano'nun 1.85+ verdiği EN YÜKSEK çizgiye Alt.
Kupon sabit 2 €, kasa 100 €, vergi %12 her kazanan kuponun net kârından. Başlangıç: data/basket_alt_basla.txt (kurulum anı); öncesi sadece 'geçmiş' karnesi.
  python3 basket_alt.py   (rapor)"""
import json, os, sqlite3, time
D = os.environ.get("SAHA_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
KASA, TUTAR, MIN_ORAN, KAY, VERGI, HEDEF = 100.0, 2.0, 1.85, (3, 4, 5, 6), .12, 100
_on = {"t": 0, "v": None}
saat = lambda t, f="%d.%m %H:%M": time.strftime(f, time.gmtime(t + 10800))


def basla():
    try: return int(open(f"{D}/basket_alt_basla.txt").read())
    except (OSError, ValueError): return 10 ** 11


def kuponlar():
    c = sqlite3.connect(f"file:{D}/basket.db?mode=ro", uri=True, timeout=20); c.row_factory = sqlite3.Row
    OL = {r["iid"]: r for r in c.execute("SELECT iid, se, sd, bitti FROM olay")}; L, gor = [], set()
    for s in c.execute("SELECT iid, t, mac, lig, dk, pazar, cizgi, se, sd, vk_taze, son_se, son_sd, kesin FROM sinyal WHERE tip='ucuz' AND taraf='Alt' AND pazar IN (140,615,616) AND vk_taze IS NOT NULL ORDER BY t, id"):
        a = (s["iid"], (s["dk"] or "")[:2])
        if a in gor: continue
        gor.add(a)
        try: z = json.loads(s["vk_taze"])
        except ValueError: continue
        v = next((z[f"+{k}"] + [k] for k in reversed(KAY) if isinstance(z.get(f"+{k}"), list) and z[f"+{k}"][1] and z[f"+{k}"][1] >= MIN_ORAN), None)
        if not v: continue
        top = lambda h, d: {140: h + d, 615: h, 616: d}[s["pazar"]]; ol = OL.get(s["iid"]); ev, _, dep = (s["mac"] or "").partition(" - ")
        x = dict(iid=s["iid"], t=s["t"], saat=saat(s["t"]), mac=s["mac"], lig=s["lig"] or "", dk=(s["dk"] or "").split("⏸")[0].strip(), skor=f"{s['se']}-{s['sd']}", sinyal=s["cizgi"], cizgi=v[0], o=v[1], k=v[-1],
                 ne={140: "Maç toplamı", 615: f"{ev} toplamı", 616: f"{dep} toplamı"}[s["pazar"]], son=None, kaz=None, kar=0.0, simdi=None)
        if s["kesin"] in (1, 2) and s["son_se"] is not None:
            y = top(s["son_se"], s["son_sd"]); x.update(son=f"{s['son_se']}-{s['son_sd']}", top=y, kaz=None if y == v[0] else y < v[0]); x["iade"] = y == v[0]; x["kar"] = 0.0 if y == v[0] else TUTAR * (v[1] - 1) * (1 - VERGI) if y < v[0] else -TUTAR
        elif ol and ol["se"] is not None: x.update(simdi=f"{ol['se']}-{ol['sd']}", top=top(ol["se"], ol["sd"]))
        L.append(x)
    c.close(); return L


def karne(L):
    B = [x for x in L if x["son"]]; S = [x for x in B if x["kaz"] is not None]; kar = sum(x["kar"] for x in B)
    return dict(n=len(B), w=sum(x["kaz"] for x in S), k=len(S), pct=round(100 * sum(x["kaz"] for x in S) / len(S)) if S else None, kar=round(kar, 2), roi=round(100 * kar / (TUTAR * len(B)), 1) if B else None, oran=round(sum(x["o"] for x in B) / len(B), 2) if B else None, mac=len({x["iid"] for x in B}))


def tablo(Y, G):
    """karne: [(başlık, [(ad, yeni, geçmiş)])] — Y yeni, G kuruluştan önceki kuponlar"""
    ar = lambda f, S: [(ad, (lambda x, lo=lo, hi=hi: f(x) is not None and lo <= f(x) < hi)) for ad, lo, hi in S]
    B = [("Oran", ar(lambda x: x["o"], [("1.85 - 1.94", 1.85, 1.95), ("1.95 - 2.09", 1.95, 2.10), ("2.10 ve üstü", 2.10, 99)])),
         ("Sinyal çizgisinin kaç sayı üstü", [(f"+{k} sayı", lambda x, k=k: x["k"] == k) for k in KAY]),
         ("Barem (maç toplamı)", ar(lambda x: x["cizgi"] if x["ne"] == "Maç toplamı" else None, [("140 altı", 0, 140), ("140 - 159.5", 140, 160), ("160 - 179.5", 160, 180), ("180 - 199.5", 180, 200), ("200 ve üstü", 200, 999)])),
         ("Çeyrek", [(f"{q}. çeyrek", lambda x, q=q: x["dk"][:2] == f"Ç{q}") for q in (1, 2, 3, 4)]),
         ("Bahis türü", [("Maç toplamı", lambda x: x["ne"] == "Maç toplamı"), ("Takım toplamı", lambda x: x["ne"] != "Maç toplamı")])]
    L = [(b, [(ad, karne([x for x in Y if f(x)]), karne([x for x in G if f(x)])) for ad, f in S]) for b, S in B]
    return [(b, [r for r in S if r[1]["n"] or r[2]["n"]]) for b, S in L if any(r[1]["n"] or r[2]["n"] for r in S)]


def sayfa():
    if _on["v"] and time.time() - _on["t"] < 30: return _on["v"]
    T = kuponlar(); b = basla(); Y = [x for x in T if x["t"] >= b]; A = [x for x in Y if not x["son"]]; B = [x for x in Y if x["son"]]; k = karne(Y)
    sm = {c: karne([x for x in Y if x["k"] == c]) for c in KAY}; kasa = KASA; 
    for x in B: kasa += x["kar"]; x["kasa"] = round(kasa, 2)
    d = dict(A=A[::-1], B=B[::-1][:150], k=k, kasa=round(kasa, 2), acik=len(A), acik_t=TUTAR * len(A), hedef=HEDEF, kalan=max(0, HEDEF - k["n"]), cz=[(c, sm[c]) for c in KAY if sm[c]["n"]], g=karne([x for x in T if x["t"] < b]), gbas=saat(T[0]["t"], "%d.%m") if T else "", basla=saat(b) if b < 10 ** 11 else "", tutar=TUTAR)
    d["tablo"] = tablo(Y, [x for x in T if x["t"] < b])
    try: d["bot"] = int((time.time() - os.path.getmtime(f"{D}/basket_ozet.json")) / 60)
    except OSError: d["bot"] = None
    _on.update(t=time.time(), v=d); return d


if __name__ == "__main__":
    d = sayfa(); f = lambda k: f"{k['n']} kupon ({k['mac']} maç) · tuttu %{k['pct']} · ort. oran {k['oran']} · kazanç {k['kar']:+.2f} € (yatırılana göre {k['roi']:+.1f}%)" if k["n"] else "henüz yok"
    print(f"başlangıç {d['basla'] or '-'} · kasa {d['kasa']:.2f} € · açık {d['acik']}\n  yeni   : {f(d['k'])}\n  geçmiş : {f(d['g'])} ({d['gbas']}'den kuruluma kadar, kural bu veriye bakılarak seçildi)")
