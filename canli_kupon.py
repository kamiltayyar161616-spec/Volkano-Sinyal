"""CANLI KUPON — iddaa'daki canlı maçları tarar, Pinnacle (7M) adil ihtimaliyle en yüksek ihtimalli seçenekleri bulur ve tek kombine kupon önerir.
Salt okuma: kupon OYNAMAZ, sadece listeler.
Ihtimal kaynağı: Pinnacle canlı 1X2 (7M _hda, marjı ayrılmış) ve Pinnacle canlı Alt/Üst ana çizgisinden çözülen gol beklentisi (λ) -> her çizgi.
Seçim (maç başına en yüksek ihtimalli 1 seçenek): ihtimal ≥ PMIN, iddaa oranı ≥ MIN_ORAN (kilitli sonuç değil), değer (iddaa × ihtimal) ≥ MIN_DEGER, pazar açık, dk ≤ 85,
skor iddaa = 7M, Pinnacle kaydı ≤ 3 dk eski.
Kupon: en yüksek ihtimalliler sırayla eklenir, toplam oran HEDEF'e ulaşınca ya da MAX_MAC olunca durur.
Kullanım: python3 canli_kupon.py [PMIN=0.75] [HEDEF=2.5] [MAX_MAC=4] [MIN_DEGER=0.80]"""
import sys, time
import ucuz_bot as U
import pin7m_canli as P7

PMIN = float(sys.argv[1]) if len(sys.argv) > 1 else 0.75
HEDEF = float(sys.argv[2]) if len(sys.argv) > 2 else 2.5
MAX_MAC = int(sys.argv[3]) if len(sys.argv) > 3 else 4
MIN_DEGER = float(sys.argv[4]) if len(sys.argv) > 4 else 0.80     # iddaa canlıda değer normalde ~0.80-0.88
MIN_ORAN, DK_MAX, TAZE = 1.20, 85, 180


def novig(a, b, c):
    try:
        s = 1 / a + 1 / b + 1 / c
        return (1 / a / s, 1 / b / s, 1 / c / s)
    except Exception:
        return None


def main():
    b = U.B()
    U.program()
    E = [x for x in b.s.get(b.EVENTS, timeout=15).json().get("data", {}).get("events", []) if x.get("il")]
    now = time.time()
    ADAY, n_esl, n_pin, YAKIN = [], 0, 0, []
    for e in E:
        mid = U.esles(e)
        if not mid:
            continue
        n_esl += 1
        try:
            d = U.SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{e['i']}", timeout=10).json().get("data") or {}
            sc = d.get("sc") or {}
            g1, g2 = int((sc.get("ht") or {}).get("c") or 0), int((sc.get("at") or {}).get("c") or 0)
            dk = float(b.num(sc.get("min")) or 0)
        except Exception:
            continue
        if dk <= 0 or dk > DK_MAX:
            continue
        g = g1 + g2
        mac = f"{e.get('hn')} - {e.get('an')}"
        lig = (U.PROG["canli"].get(mid) or {}).get("lig") or ""
        P = []                                           # (sec, ihtimal)
        O = [o for o in U.pin_ou(mid) if (o[4], o[5]) == (g1, g2) and now - o[0] <= TAZE]
        lam = None
        if O:
            try:
                lam = U.PC._lam(O[-1][1], g, O[-1][2], O[-1][3])
            except Exception:
                lam = None
        try:
            h = P7._son(P7.HDA, mid, ("p1", "p2", "p3"))
        except Exception:
            h = None
        ms = novig(h[1], h[2], h[3]) if h and (h[4], h[5]) == (g1, g2) and now - h[0] <= TAZE and min(h[1:4]) > 1 else None
        if lam is None and ms is None:
            continue
        n_pin += 1
        for m in d.get("m", []):
            if m.get("s") != 1:
                continue
            st = str(m.get("st"))
            od = {str(x.get("n")).strip(): b.num(x.get("odd")) for x in m.get("o", [])}
            if st == "4" and ms:
                for ad, p in zip(("1", "X", "2"), ms):
                    o = od.get(ad) or (od.get("0") if ad == "X" else None)
                    if o:
                        P.append((f"MS {ad}", p, o))
            elif st == "14" and lam is not None:
                try:
                    L = float(m.get("sov"))
                except (TypeError, ValueError):
                    continue
                if L <= g:
                    continue
                pu = 1 / U.PC._ust_adil(L, g, lam)
                if od.get("Üst"):
                    P.append((f"Üst {L:g}", pu, od["Üst"]))
                if od.get("Alt"):
                    P.append((f"Alt {L:g}", 1 - pu, od["Alt"]))
        uygun = [(sec, p, o, o * p) for sec, p, o in P if p >= PMIN and o >= MIN_ORAN and o * p >= MIN_DEGER]
        aday2 = [(sec, p, o, o * p) for sec, p, o in P if o >= MIN_ORAN and p >= 0.55]
        if aday2:
            z = max(aday2, key=lambda z: z[1])
            YAKIN.append((z[1], z[0], z[2], z[3], int(dk), f"{g1}-{g2}", mac))
        if uygun:
            sec, p, o, r = max(uygun, key=lambda z: (z[1], z[3]))
            ADAY.append({"mac": mac, "lig": lig, "dk": int(dk), "skor": f"{g1}-{g2}", "sec": sec, "p": p, "o": o, "r": r, "iid": e["i"]})
    ADAY.sort(key=lambda a: (-a["p"], -a["r"]))
    print(f"iddaa canlı {len(E)} · 7M eşleşen {n_esl} · Pinnacle oranlı {n_pin} · uygun seçenek {len(ADAY)} "
          f"(ihtimal ≥ %{100 * PMIN:.0f}, iddaa ≥ {MIN_ORAN}, değer ≥ {MIN_DEGER})\n")
    print("== EN YÜKSEK İHTİMALLİLER (maç başına 1)")
    for a in ADAY[:15]:
        print(f"  %{100 * a['p']:4.1f}  {a['sec']:8s} @{a['o']:<5}  değer {a['r']:.2f} · {a['dk']:2d}' {a['skor']} · {a['mac'][:40]} [{a['lig'][:22]}]")
    if not ADAY and YAKIN:
        print("  (kurala uyan yok) — maç başına en yüksek ihtimalli seçenek, oranı ≥ 1.20 olan:")
        for p, sec, o, r, dk, sk, mac in sorted(YAKIN, reverse=True)[:12]:
            print(f"    %{100 * p:4.1f}  {sec:8s} @{o:<5}  değer {r:.2f} · {dk:2d}' {sk} · {mac[:40]}")
    K, top, pk = [], 1.0, 1.0
    for a in ADAY:
        if len(K) >= MAX_MAC or top >= HEDEF:
            break
        K.append(a); top *= a["o"]; pk *= a["p"]
    print(f"\n== KUPON ({len(K)} maç)")
    for a in K:
        print(f"  {a['dk']:2d}' {a['skor']}  {a['mac'][:42]:42s}  {a['sec']:8s} @{a['o']}  (Pinnacle %{100 * a['p']:.0f})")
    if K:
        print(f"  TOPLAM ORAN {top:.2f} · tutma ihtimali (Pinnacle) %{100 * pk:.0f} · beklenen dönüş x{top * pk:.2f}")
    else:
        print("  şu an kurala uyan seçenek yok")


if __name__ == "__main__":
    main()
