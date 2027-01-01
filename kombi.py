"""Açılış Oranları ANA kuponlarından kombine (toplam oran 2.00'yi geçince kapanır). BU DOSYA BAHİS GÖNDERMEZ, hiçbir kaydı değiştirmez.
  python3 kombi.py [kaç saat ilerisi, varsayılan 24]
1) Biten ana kuponlar kombine yapılsaydı ne olurdu  2) Şu anki Volkano oranlarıyla hangi kombineler çıkar"""
import os, random, sqlite3, sys, time
KOK = os.environ.get("K", "/root/Volkano-Sinyal"); sys.path.insert(0, KOK); os.chdir(KOK)
SAAT = float(sys.argv[1]) if len(sys.argv) > 1 else 24; HEDEF, TUTAR, VERGI = 2.0, .50, .12; now = time.time(); sa = lambda t: time.strftime("%d.%m %H:%M", time.gmtime(t + 10800))
AD = {"U1.5": "Üst 1.5", "U2.5": "Üst 2.5", "A2.5": "Alt 2.5", "A3.5": "Alt 3.5"}; net = lambda o: (o - 1) * (1 - VERGI)
c = sqlite3.connect("file:data/acilis_oran_birebir.db?mode=ro", uri=True, timeout=30); c.row_factory = sqlite3.Row
B = c.execute("SELECT * FROM kupon WHERE kasa='ana' AND durum IN ('kazandi','kaybetti') ORDER BY ko, id").fetchall(); A = c.execute("SELECT * FROM kupon WHERE kasa='ana' AND durum='acik' AND ko BETWEEN ? AND ? ORDER BY ko, id", (now + 300, now + SAAT * 3600)).fetchall(); c.close()


def tekle(L):
    """aynı maçtan tek seçim: geçmişte en çok tutan"""
    S = {}
    for r in L:
        if r["iid"] not in S or r["tut"] / r["n"] > S[r["iid"]]["tut"] / S[r["iid"]]["n"]: S[r["iid"]] = r
    return sorted(S.values(), key=lambda r: (r["ko"], r["id"]))


def grupla(L, oran):
    G, g, o = [], [], 1.0
    for r in L:
        g.append(r); o *= oran(r)
        if o >= HEDEF: G.append((g, o)); g, o = [], 1.0
    return G, g, o


T = tekle(B); print(f"1) GEÇMİŞ: biten {len(B)} ana kupon, {len(T)} maç, {sum(r['durum'] == 'kazandi' for r in T)} tuttu, ortalama oran {sum(r['oran'] for r in T) / max(len(T), 1):.2f}")
def hesap(G): return len(G), sum(all(r["durum"] == "kazandi" for r in g) for g, _ in G), sum(net(o) if all(r["durum"] == "kazandi" for r in g) else -1 for g, o in G) * TUTAR
if T:
    n, w, k = hesap(grupla(T, lambda r: r["oran"])[0]); print(f"   sırayla kombine: {n} kupon, {w} tuttu, {k:+.2f} € ({TUTAR:.2f} €'dan, vergi dahil)"); R = []; rng = random.Random(1)
    for _ in range(3000): L = T[:]; rng.shuffle(L); R.append(hesap(grupla(L, lambda r: r["oran"])[0]))
    print(f"   maçlar başka türlü eşleşseydi: ortalama {sum(x[0] for x in R) / 3000:.1f} kupon, {sum(x[2] for x in R) / 3000:+.2f} € · en kötü {min(x[2] for x in R):+.2f} € · en iyi {max(x[2] for x in R):+.2f} €")
T = tekle(A); print(f"\n2) ÖNÜMÜZDEKİ {SAAT:.0f} SAAT: {len(A)} açık ana kupon, {len(T)} maç. Volkano'nun şu anki oranları okunuyor...", flush=True)
import joe
CAN, yok = {}, []
for r in T:
    ev, _, dep = r["mac"].partition("|")
    try: pz, e, m = joe._vk_pazarlar(ev, dep, r["ko"], ham=True)
    except Exception as ex: yok.append((r, type(ex).__name__)); continue
    time.sleep(.3); s = r["sec"]; x = None
    if pz:
        g = lambda p, b="": ((pz.get(p) or {}).get(b) or {}); ms = g("1")
        if s in "1X2": x = ms.get(s)
        elif s[0] in "UA" and "." in s: q = g("18", str(float(s[1:]))); x = next((q[k] for k in (("OVER", "VIŠE", "VISE") if s[0] == "U" else ("UNDER", "MANJE")) if k in q), None)
        elif all(k in ms for k in "1X2"):
            D = [v[""] for v in pz.values() if set(v.get("") or {}) == {"1X", "X2", "12"}]; b = {"1X": "1X", "X2": "X2", "12": "12"}; f = {k: 1 / sum(1 / ms[z]["od"] for z in k) for k in b}
            if D: x = min(D, key=lambda q: sum(abs(q[k]["od"] / f[k] - 1) for k in b)).get(s)
    if not x or x["od"] <= 1: yok.append((r, "Volkano'da şu an yok")); continue
    e, m = e or {}, m or {}; eksik = [a for a, v in (("maç no", next((v for k in ("ai", "id", "mac_id", "event_id") for v in (e.get(k), m.get(k)) if v), None)), ("seçenek no", x["b"].get("id") or x["b"].get("i")), ("lig", m.get("lig_id") or m.get("lig") or e.get("lei"))) if not v]
    CAN[r["id"]] = (x["od"], eksik)
G, kal, ko = grupla([r for r in T if r["id"] in CAN], lambda r: CAN[r["id"]][0]); print(f"   oranı bulunan {len(CAN)} maç → {len(G)} kombine · toplam yatırılacak {len(G) * TUTAR:.2f} € · maç sayısı " + ", ".join(f"{k}'li {sum(len(g) == k for g, _ in G)}" for k in sorted({len(g) for g, _ in G})))
for i, (g, o) in enumerate(G, 1):
    print(f"\n   KUPON {i} · toplam {o:.2f} · {TUTAR:.2f} € → kazanırsa vergiden sonra +{net(o) * TUTAR:.2f} €")
    for r in g: print(f"     {sa(r['ko'])}  {r['mac'].replace('|', ' - ')[:44]:45}{AD.get(r['sec'], r['sec']):9}{CAN[r['id']][0]:.2f}  (kesildiğinde {r['oran']:.2f} · geçmiş {r['tut']}/{r['n']})" + (f"  EKSİK: {CAN[r['id']][1]}" if CAN[r["id"]][1] else ""))
if kal: print(f"\n   2.00'ye yetmeyen artık: {len(kal)} maç, toplam {ko:.2f} (yeni kupon gelene kadar bekler)")
if yok: print(f"   oranı okunamayan {len(yok)}: " + "; ".join(f"{r['mac'].replace('|', ' - ')} ({n})" for r, n in yok[:8]))
