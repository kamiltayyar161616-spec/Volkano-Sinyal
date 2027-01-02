"""KOMBİ BOT (01.01 kullanıcı): Açılış Oranları ANA kuponlarından Volkano'da GERÇEK PARAYLA kombine.
Kurallar: başlama saatine göre sırala, aynı maçtan tek seçim (geçmişte en çok tutan), TAM 5 MAÇ (01.01 kullanıcı; önce 4) ve toplam en az 2.00 olunca gönder (5 maçın toplamı 2.00'nin altındaysa düşük oranlı maç bekler, sıradaki denenir). Her maç bir kez.
ZAMAN (01.01 kullanıcı): kupon, içindeki İLK maçın başlamasına 30 dk kala oynanır; diğer 4 maç ondan sonra başlayan en yakın maçlardır.
AYNI GÜN (01.01 kullanıcı): 5 maçın hepsi aynı günün maçı; gün sabah 06:00'dan ertesi 06:00'ya. Gün sonunda 5 maç dolmazsa kalanlar oynanmaz.
24 saat içinde başlayacak, başlamasına en az 5 dk olan maçlar · kupon 0.50 € · oran göndermeden hemen önce yeniden okunur, değişirse kabul YOK · 5 dk'da bir bakar
Günlük en çok kupon sayısını başlatırken kullanıcı verir (gün = Türkiye günü) · ret gelirse kupondaki en düşük oranlı maç çıkarılıp 10 sn sonra yeni 5'li denenir, üst üste 6 ret gelirse kendini durdurur (02.01) · cevabı belirsiz kalan kupon tekrar gönderilmez
  python3 kombi_bot.py dene (GÖNDERMEZ) · basla 5 (GERÇEK PARA, günde en çok 5) · dur · rapor"""
import itertools, json, math, os, sqlite3, subprocess, sys, time, traceback
KOK = os.environ.get("K", "/root/Volkano-Sinyal"); KL = os.environ.get("KL", "/root/volkano-bot"); sys.path.insert(0, KOK)
AYAR, KAYIT = KL + "/KOMBI_CANLI", KL + "/kombi_oynanan.jsonl"; MAC, HEDEF, TUTAR, SAAT, VERGI, ARA, RET, KALA = 5, 2.0, .50, 24, .12, 300, 6, 1800
AD = {"U1.5": "Üst 1.5", "U2.5": "Üst 2.5", "A2.5": "Alt 2.5", "A3.5": "Alt 3.5"}; sa = lambda t, f="%d.%m %H:%M": time.strftime(f, time.gmtime(t + 10800))
def log(*a): print(sa(time.time(), "%d.%m %H:%M:%S"), *a, flush=True)
def kayitlar():
    try: return [json.loads(x) for x in open(KAYIT, encoding="utf-8") if x.strip()]
    except FileNotFoundError: return []
def yaz(x):
    with open(KAYIT, "a", encoding="utf-8") as f: f.write(json.dumps(x, ensure_ascii=False, default=str) + "\n"); f.flush(); os.fsync(f.fileno())
def son_hal():
    S = {}
    for x in kayitlar(): S[x["no"]] = {**S.get(x["no"], {}), **x}
    return S


def adaylar(kullanilan):
    now = time.time(); c = sqlite3.connect(f"file:{KOK}/data/acilis_oran_birebir.db?mode=ro", uri=True, timeout=30); c.row_factory = sqlite3.Row
    A = c.execute("SELECT * FROM kupon WHERE kasa='ana' AND durum='acik' AND ko BETWEEN ? AND ? ORDER BY ko, id", (now + 300, now + SAAT * 3600)).fetchall(); c.close(); S = {}
    for r in A:
        if r["iid"] in kullanilan: continue
        if r["iid"] not in S or r["tut"] / r["n"] > S[r["iid"]]["tut"] / S[r["iid"]]["n"]: S[r["iid"]] = r
    return sorted(S.values(), key=lambda r: (r["ko"], r["id"]))


def oku(r):
    """-> (oran, Volkano bahis satırı) ya da (None, neden)"""
    import joe, vk_bot as V
    ev, _, dep = r["mac"].partition("|"); time.sleep(.3)
    try: pz, e, m = joe._vk_pazarlar(ev, dep, r["ko"], ham=True)
    except Exception as ex: return None, "okuma hatası " + type(ex).__name__
    if not pz: return None, "maç bulunamadı" if not m else "maçın pazarları kapalı"
    s, x = r["sec"], None; g = lambda p, b="": ((pz.get(p) or {}).get(b) or {}); ms = g("1")
    if s in ("1", "X", "2"): x = ms.get(s)   # 02.01: "1X" ve "X2" yazıları "1X2" içinde geçtiği için yanlışlıkla buraya düşüyor, kapalı sanılıyordu
    elif s[0] in "UA" and "." in s: q = g("18", str(float(s[1:]))); x = next((q[k] for k in (("OVER", "VIŠE", "VISE") if s[0] == "U" else ("UNDER", "MANJE")) if k in q), None)
    elif all(k in ms for k in "1X2"):
        D = [v[""] for v in pz.values() if set(v.get("") or {}) == {"1X", "X2", "12"}]; f = {k: 1 / sum(1 / ms[z]["od"] for z in k) for k in ("1X", "X2", "12")}
        if D: x = min(D, key=lambda q: sum(abs(q[k]["od"] / f[k] - 1) for k in f)).get(s)
    if not x or x["od"] <= 1: return None, f"bu seçenek kapalı (açık pazar {len(pz)})"
    g_, _ = V._govde(x["b"], x["m"], x["od"], e, m, TUTAR, None, False); b = g_["TicketBets"][0]; b["BetCode"] = b.get("BetCode") or x["b"].get("bc") or (e or {}).get("bc"); b["LeagueId"] = b.get("LeagueId") or (e or {}).get("lei"); b["MarketName"] = b.get("MarketName") or ("1X2" if s in ("1", "X", "2") else "Total" if s[0] in "UA" else "Double chance")   # boş gidince Volkano kuponu almıyor; 1X2/Total canlı botta kabul edilen adlar
    eksik = [k for k in ("EventId", "EventStartTime", "EventMarketBetId", "LeagueId", "MarketId", "MarketName", "EventMarketBetName") if not b.get(k)]
    if eksik: return None, f"eksik alan {eksik}"
    if b.get("IsLive"): return None, "maç başlamış"
    return x["od"], b


def kupon_bul(kullanilan, yok=None):
    """-> [(seçim, oran, satır)], toplam · tam MAC maç ve en az 2.00; başlama saati en erken olanlar. Yoksa None"""
    G, L, yakin = [], adaylar(kullanilan), time.time() + KALA
    if not L or L[0]["ko"] > yakin: return None, f"sıradaki maç {sa(L[0]['ko'])}, {KALA // 60} dk kala bakılacak" if L else "24 saat içinde uygun maç yok"
    gun = lambda ko: (ko + 10800 - 21600) // 86400; L = [r for r in L if gun(r["ko"]) == gun(L[0]["ko"])]      # aynı günün maçları (06:00-06:00, gece maçları o günden sayılır)
    for r in L:
        od, b = oku(r)
        if not od:
            if yok is not None: yok.append((r, b))
            continue
        for u in itertools.combinations(G, MAC - 1):
            o = od * math.prod(x[1] for x in u)
            if o >= HEDEF and u[0][0]["ko"] <= yakin: return [*u, (r, od, b)], o
        G.append((r, od, b))
    return None, f"{MAC} maçla 2.00 çıkmıyor (bugün oranı okunan {len(G)} maç kaldı)"


def metin(G): return " + ".join(f"{r['mac'].replace('|', ' - ')} {AD.get(r['sec'], r['sec'])} @{od:.2f}" for r, od, _ in G)


def gonder(G):
    import vk_canli as K, vk_bot as V
    Y = [(r, *oku(r)) for r, _, _ in G]                                # hemen önce yeniden oku
    if any(not od for _, od, _ in Y): return None, "göndermeden önce bir maç kapandı"
    o = 1.0
    for _, od, _ in Y: o *= od
    if o < HEDEF: return None, f"oran {o:.2f}'ye düştü"
    if (V._jwt_bitis(V._tok_oku().get("accessToken")) or 0) - time.time() < 330: time.sleep(20)   # anahtarı canlı botla aynı anda yenilememek için
    no = f"K{time.time_ns() // 1000000}"; kay = {"no": no, "t": int(time.time()), "durum": "gonderiliyor", "tutar": TUTAR, "oran": round(o, 3), "ayak": [{"iid": r["iid"], "mac": r["mac"], "sec": r["sec"], "oran": od, "ko": r["ko"]} for r, od, _ in Y]}; yaz(kay)
    g = {"ActionCreatedDatetime": None, "ActionId": None, "AcceptPriceChanges": False, "ClientFingerprint": None, "Systems": None, "Amount": TUTAR, "TicketBets": [b for _, _, b in Y], "Currency3LetterId": "EUR", "Context": "Sport", "SplitTicket": False}
    try: ok, s = K._gonder(g)
    except Exception as ex: yaz({"no": no, "durum": "belirsiz", "neden": repr(ex)[:200]}); return no, "belirsiz: " + repr(ex)[:100]
    d = "oynandi" if ok else "belirsiz" if s.get("son_durum") in ("Beklemede", "Bulunamadi") else "ret"; yaz({"no": no, "durum": d, **s}); return no, d if d != "ret" else f"ret ({s.get('son_durum') or s.get('payin_st')}) {str(s.get('payin'))[:250]}"


def calis():
    log(f"KOMBİ BOT başladı · {MAC} maç · ilk maça {KALA // 60} dk kala · aynı günün maçları · günde en çok", open(AYAR).read().strip(), "kupon"); ret = 0; once = ""; cik = set()
    while True:
        try:
            if not os.path.exists(AYAR): log("durduruldu"); return
            lim = int(open(AYAR).read()); S = son_hal(); gun = sa(time.time(), "%Y%m%d"); say = sum(x["durum"] != "ret" and sa(x["t"], "%Y%m%d") == gun for x in S.values())
            if say < lim:
                G, o = kupon_bul({a["iid"] for x in S.values() if x["durum"] != "ret" for a in x["ayak"]} | cik)
                if G:
                    no, n = gonder(G); log("OYNANDI" if n == "oynandi" else "OLMADI", no or "", f"toplam {o:.2f}", metin(G), "" if n == "oynandi" else "· " + n); ret = 0 if n == "oynandi" else ret + 1 if str(n).startswith("ret") else ret
                    if str(n).startswith("belirsiz"): log("cevap belirsiz, bu maçlar tekrar oynanmaz")
                    if ret >= RET: os.remove(AYAR); log(f"üst üste {RET} ret geldi, KENDİNİ DURDURDU"); return
                    if n == "oynandi": time.sleep(20); continue
                    if str(n).startswith("ret"):                       # 02.01: aynı 5'liyi tekrar gönderme; en düşük oranlı maçı çıkar, hemen yenisini dene
                        d = min(G, key=lambda x: x[1]); cik.add(d[0]["iid"]); log("çıkarıldı, yeni 5'li deneniyor:", d[0]["mac"].replace("|", " - "), d[1]); time.sleep(10); continue
                elif once != o: once = o; log(o)
            elif once != gun: once = gun; log(f"bugünkü {lim} kupon doldu, yarını bekliyor")
        except Exception: traceback.print_exc()
        time.sleep(ARA)


def dene():
    K, yok = {a["iid"] for x in son_hal().values() if x["durum"] != "ret" for a in x["ayak"]}, []
    print("DENEME, hiçbir şey gönderilmiyor. Oranlar okunuyor..."); G, o = kupon_bul(K, yok)
    if G: print(f"\nİLK GİDECEK KUPON · {len(G)} maç · toplam {o:.2f} · {TUTAR:.2f} €"); [print(f"  {sa(r['ko'])}  {r['mac'].replace('|', ' - ')}  {AD.get(r['sec'], r['sec'])}  {od:.2f}") for r, od, _ in G]
    else: print(o)
    for r, n in yok: print(f"  atlanan: {r['mac'].replace('|', ' - ')} {AD.get(r['sec'], r['sec'])} · {n}")


def basla():
    if len(sys.argv) < 3 or not sys.argv[2].isdigit() or not 0 < int(sys.argv[2]) < 100: sys.exit("Günlük sınırı yaz: python3 kombi_bot.py basla 5")
    open(AYAR, "w").write(sys.argv[2]); open("/etc/systemd/system/kombi-bot.service", "w").write(f"[Unit]\nDescription=Kombi bot (gercek para)\nAfter=network-online.target\n[Service]\nWorkingDirectory={KOK}\nExecStart={sys.executable} -u {os.path.abspath(__file__)} calis\nRestart=on-failure\nRestartSec=60\nMemoryMax=400M\n[Install]\nWantedBy=multi-user.target\n")
    for k in (["daemon-reload"], ["enable", "kombi-bot"], ["restart", "kombi-bot"]): subprocess.run(["systemctl", *k], capture_output=True)
    print(f"BAŞLADI · gerçek para · kupon {TUTAR:.2f} € · günde en çok {sys.argv[2]} ({int(sys.argv[2]) * TUTAR:.2f} €). İlk 100 saniye:", flush=True); time.sleep(100); subprocess.run(["journalctl", "-u", "kombi-bot", "-n", "8", "--no-pager", "-o", "cat"])


def dur():
    if os.path.exists(AYAR): os.remove(AYAR)
    subprocess.run(["systemctl", "disable", "--now", "kombi-bot"], capture_output=True); print("DURDU, yeni kupon oynanmaz. Oynanmış kuponlar Volkano'da durur.")


def rapor():
    import vk_bot as V
    S = [x for x in son_hal().values() if x["durum"] in ("oynandi", "belirsiz", "gonderiliyor")]; at, _ = V.token(); w = l = a = 0; net = 0.0
    print("çalışıyor" if os.path.exists(AYAR) else "durmuş")
    for x in S:
        _, z = V._http(V.env("sport.api.integration") + "api/public/Ticket/GetMyTicketDetails", {"ticketId": x.get("ticket")}, tok=at, params={"t": V.env("tenant.id")}) if x.get("ticket") else (0, {}); z = z if isinstance(z, dict) else {}; st = str(z.get("status") or x["durum"]).lower(); o = z.get("totalOdds") or x["oran"]
        if st in ("won", "paid", "payedout", "paidout", "win"): w += 1; k = float(z.get("netMaxWinAmount") or 0) - TUTAR if z.get("netMaxWinAmount") else (float(o) - 1) * (1 - VERGI) * TUTAR; net += k; t = f"KAZANDI {k:+.2f} €"
        elif st in ("lost", "lose"): l += 1; net -= TUTAR; t = f"kaybetti {-TUTAR:+.2f} €"
        else: a += 1; t = st
        print(f"{sa(x['t'])} · {len(x['ayak'])} maç @{float(o):.2f} · {t}\n    " + "\n    ".join(f"{sa(b['ko'])} {b['mac'].replace('|', ' - ')} {AD.get(b['sec'], b['sec'])} {b['oran']:.2f}" for b in x["ayak"]))
    print(f"\nkazanan {w} · kaybeden {l} · açık/iade {a} · net {net:+.2f} €")


if __name__ == "__main__": {"calis": calis, "dene": dene, "basla": basla, "dur": dur, "rapor": rapor}.get((sys.argv[1:] or ["?"])[0], lambda: print(__doc__))()
