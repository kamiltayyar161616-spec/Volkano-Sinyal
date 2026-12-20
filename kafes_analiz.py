"""19.12/20.12 kullanıcı: SİNYAL ÖNCESİ İŞARETLER — kafes tablosunu SADECE OKUR.
Her sinyal (ucuz / iddaa_sinyal) ve kontrol (rastgele maç) için, sinyal anından önceki aynı skorlu dakikalarda:
  - oynanacak Üst çizgisinin iddaa oranı ne zaman düşmeye başladı (zirveden %3 / %8 aşağı), sinyalden kaç sn önce
  - değer (iddaa oranı × Pinnacle ihtimali, λ kayıtlıysa) 0.80 / 0.70 / 0.60 altına kaç sn önce indi
  - maç sonu Alt/Üst pazarı sinyalden önceki 3 dk'da kapandı mı (askı)
Kontrol maçlarındaki oranla karşılaştırılır: işaret sinyalde sık, kontrolde seyrekse işe yarar."""
import json, math, sqlite3, statistics, sys, zlib

DB = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/data/ucuz_bot.db"


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


try:                                                  # 20.12: değer = ucuz_bot'un KENDİ adil oran fonksiyonuyla (sinyal ile aynı hesap)
    sys.path.insert(0, "/root/Volkano-Sinyal")
    import ucuz_bot as _U
    _PC = _U.PC
    YONTEM = "ucuz_bot PC._ust_adil"
except Exception as _e:
    _PC, YONTEM = None, f"Poisson (ucuz_bot yüklenemedi: {_e!r:.60})"


def p_ust(L, g, lam):
    if _PC:
        return 1 / _PC._ust_adil(L, g, lam)
    k = int(round(L - g + 0.5))
    return 1 - sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(k))


def incele(S, T0, cz=None):
    if not S:
        return None
    g1, g2 = S[-1][2], S[-1][3]
    g = g1 + g2
    seg = [x for x in S if (x[2], x[3]) == (g1, g2) and x[0] <= T0 + 5]
    if len(seg) < 4 or T0 - seg[-1][0] > 60:            # 20.12: eski (taranmayan maç) kayıtları at
        return None
    L = cz if cz is not None else g + 1.5
    key = f"14|{L:g}" if float(L).is_integer() is False else f"14|{L}"
    U, D, A = [], [], []
    for x in seg:
        P = x[5] or {}
        m = P.get(f"14|{L}") or P.get(f"14|{L:g}") or P.get(f"14|{float(L)}")
        acik = bool(m) and m[0] == 1
        A.append((x[0], acik))
        u = f((m[1] or {}).get("Üst")) if m else None
        if u and acik:
            U.append((x[0], u))
            if len(x) >= 7 and x[6]:
                D.append((x[0], u * p_ust(L, g, x[6])))
    if len(U) < 3:
        return None
    tmax, umax = max(U, key=lambda z: z[1])
    sonra = [z for z in U if z[0] >= tmax]
    def ilk(esik):
        for t, u in sonra:
            if u <= umax * (1 - esik):
                return T0 - t
        return None
    def deger(esik):
        for t, d in D:
            if d <= esik:
                return T0 - t
        return None
    ask = [t for t, a in A if not a and T0 - t <= 180]
    return {"dus3": ilk(0.03), "dus8": ilk(0.08), "toplam_dus": round(1 - U[-1][1] / umax, 3),
            "d80": deger(0.80), "d70": deger(0.70), "d60": deger(0.60), "lam": bool(D),
            "aski": (T0 - max(ask)) if ask else None, "pencere": seg[-1][0] - seg[0][0]}


c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
R = {"ucuz": [], "iddaa_sinyal": [], "kontrol": []}
for iid, t, kay, ana, n, z in c.execute("SELECT iid, t, kaynak, anahtar, n, z FROM kafes ORDER BY t"):
    try:
        S = json.loads(zlib.decompress(z))
    except Exception:
        continue
    cz = None
    if kay == "ucuz":
        if not str(ana).startswith("Üst"):
            continue
        cz = f(str(ana).split()[-1])
    r = incele(S, t, cz)
    if r:
        R.setdefault(kay, []).append(r)


def oz(L, k, sinir):
    v = [x[k] for x in L if x[k] is not None]
    oran = 100 * sum(1 for x in v if x <= sinir) / len(L) if L else 0
    return f"%{oran:3.0f}" + (f" (ort {statistics.median(v):.0f} sn)" if v else "")


print(f"kafes: ucuz {len(R['ucuz'])} · iddaa_sinyal {len(R['iddaa_sinyal'])} · kontrol {len(R['kontrol'])} (λ'lı: {sum(x['lam'] for L in R.values() for x in L)})")
print("değer yöntemi:", YONTEM)
print(f"pencere ortanca: {statistics.median([x['pencere'] for L in R.values() for x in L] or [0]):.0f} sn")
print(f"\n{'işaret (sinyalden önce)':38} {'UCUZ':>20} {'İDDAA SİNYAL':>20} {'KONTROL':>20}")
for ad, k, s in (("oran zirveden %3 düştü · 60 sn içinde", "dus3", 60), ("oran zirveden %3 düştü · 120 sn", "dus3", 120),
                 ("oran zirveden %3 düştü · 300 sn", "dus3", 300), ("oran zirveden %8 düştü · 120 sn", "dus8", 120),
                 ("değer ≤0.80 (pencerede)", "d80", 9999), ("değer ≤0.70 (pencerede)", "d70", 9999), ("değer ≤0.60 (pencerede)", "d60", 9999),
                 ("pazar askıya alındı · son 60 sn", "aski", 60), ("pazar askıya alındı · son 180 sn", "aski", 180)):
    print(f"{ad:38} {oz(R['ucuz'], k, s):>20} {oz(R['iddaa_sinyal'], k, s):>20} {oz(R['kontrol'], k, s):>20}")
for ad in ("ucuz", "iddaa_sinyal", "kontrol"):
    L = R[ad]
    if L:
        print(f"{ad}: zirveden toplam düşüş ortanca %{100 * statistics.median([x['toplam_dus'] for x in L]):.0f}")
