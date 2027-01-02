"""02.01: 1) canlı botun okuma yolu ŞU AN oynanan maçlarda çalışıyor mu (maçı buluyor mu, Üst çizgisi/oranı geliyor mu, kaç sn sürüyor)  2) Avcı SX Bet: bugün hangi maçlar şarta yaklaştı. SADECE OKUR, kupon göndermez."""
import collections, json, os, sqlite3, subprocess, sys, time
K = "/root/Volkano-Sinyal"; sys.path.insert(0, K); os.chdir(K); D = K + "/data/"; now = time.time()
ro = lambda p: sqlite3.connect(f"file:{D}{p}?mode=ro", uri=True, timeout=30); sa = lambda t: time.strftime("%H:%M", time.gmtime(t + 10800))
sys.stdout.reconfigure(line_buffering=True); print("### 1 CANLI OKUMA SINAVI ·", sa(now))
import vk_canli as C, joe, vk_akis
C.log = lambda *a, **k: None; C._gol_kayit = lambda *a, **k: None                      # kayıtlara bir şey yazmasın
y = ro("iddaa_yuzde.db"); u = ro("ucuz_bot.db"); M = []
for iid, ev, dep, ko in y.execute("SELECT iid, ev, dep, ko FROM mac WHERE ko BETWEEN ? AND ? ORDER BY ko", (now - 6300, now - 120)):
    r = u.execute("SELECT g1, g2, t FROM skor WHERE iid=? ORDER BY t DESC LIMIT 1", (iid,)).fetchone()
    if r: M.append((iid, ev, dep, ko, r[0], r[1]))
print("iddaa'da canlı görünen", len(M), "maç · en çok 45'ine bakılıyor"); vk_akis.basla(); time.sleep(12); print("akış:", vk_akis.durum()); S, hata, sure = collections.Counter(), [], []
M = M[:: max(1, len(M) // 45)][:45]
for tur in (1, 2):                                                                          # ilk turda akışa abone olur, ikinci turda oran okunur
    for iid, ev, dep, ko, g1, g2 in M:
        k = dict(key=f"SINA|{iid}", iid=iid, mac=f"{ev} - {dep}", g1=g1, g2=g2, cz=g1 + g2 + .5, st=int(now), t=int(now), dk=(now - ko) / 60); t0 = time.time()
        try: g, b = C._bahis(k)
        except Exception as e: g, b = None, "HATA " + repr(e)[:100]
        if tur == 1: continue
        sure.append(time.time() - t0); b = b if isinstance(b, str) else f"AÇIK @{b['o']}"
        ad = "AÇIK, oran geliyor" if g else "çizgi yukarıda" if "gol atılmış" in b else "maç bulunamadı" if "bulunamadı" in b else "akış gelmedi" if "akış bekleniyor" in b or "maç numarası" in b else "şu an kapalı" if "kapalı" in b else "diğer"
        S[ad] += 1; yol = "isim" if joe._vk_pazarlar(ev, dep, ko, ham=True)[0] else "betradar/yok"
        print(f"  {sa(ko)} {k['mac'][:40]:40} {g1}-{g2} Üst {k['cz']:g} · {yol:12} · {b[:110]}")
    if tur == 1: time.sleep(8)
print("  ÖZET:", dict(S), f"· okuma ortalama {sum(sure) / max(1, len(sure)):.1f} sn, en uzun {max(sure or [0]):.1f} sn")
J = subprocess.run(["journalctl", "-u", "vk-canli", "--since", "-4h", "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout.split("\n"); print("  botun son 4 saatteki hata satırları:"); [print("   ", x[:220]) for x in [x for x in J if any(z in x.lower() for z in ("hata", "traceback", "error", "akış", "kopma", "429"))][-8:]]
print("\n### 2 AVCI SX BET, bugün şarta en çok yaklaşanlar (gereken: SX düşüş ≥%15 VE 1xBet adilden ≥%10 yüksek)")
a = ro("avci/avci.db"); L = []; n = a.execute("SELECT COUNT(DISTINCT mid), COUNT(*), MIN(at) FROM snap").fetchone(); print("  SX oranı izlenen", n[0], "maç,", n[1], "okuma, ilk", n[2])
ad = {m: f"{h} - {w}" for m, h, w in ro("nowgoal.db").execute("SELECT mid, home, away FROM ng_match WHERE kickoff_utc > ?", (time.strftime("%Y-%m-%d", time.gmtime(now - 172800)),))}; B = {}
for mid, at, p, x, o in a.execute("SELECT mid, at, pin, xb, pin_acilis FROM snap"):
    p, x, o = json.loads(p), json.loads(x) if x else None, json.loads(o); t = sum(1 / v for v in p)
    for i in range(3):
        d = 1 - p[i] / o[i]; f = x[i] * (1 / p[i]) / t - 1 if x and x[i] else None; z = (min(d / .15, (f if f is not None else -1) / .10), d, f, "1X2"[i], o[i], p[i], x[i] if x else None, at[11:16])
        if (mid, i) not in B or z[0] > B[(mid, i)][0]: B[(mid, i)] = z
for (mid, i), z in sorted(B.items(), key=lambda q: -q[1][0])[:10]: print(f"  {str(ad.get(mid) or mid)[:38]:38} {z[3]} · SX {z[4]}->{z[5]} düşüş %{100 * z[1]:.0f} · 1xBet {z[6]} adilden %{100 * (z[2] or 0):+.0f} · {'ŞARTI GEÇTİ' if z[0] >= 1 else 'yetmedi'}")
print("  düşüşü %15'i geçen seçenek:", sum(z[1] >= .15 for z in B.values()), "· 1xBet'i %10+ yüksek olan:", sum((z[2] or 0) >= .10 for z in B.values()), "· kayıtlı sinyal:", a.execute("SELECT COUNT(*) FROM sinyal").fetchone()[0]); sys.stdout.flush(); os._exit(0)
