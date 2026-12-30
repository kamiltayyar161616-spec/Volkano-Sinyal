"""YAMA48 (31.12, kullanıcı: "bot bu haliyle zarar ediyor, +1.5 değil de 0.5 üste döndür"): canlı bot sinyal skoru + 0.5 Üst oynar (1 gol daha yeter).
Alt sınırlar aynı kuralla (başa baş + %10, %12 vergi) +0.5 için geçmişten hesaplanır; ilk 90 sn'de gol gelen sinyaller sayılmaz (oynanamıyordu).
Açık/kapalı dakikalar, 30 dk bekleme, 0.50 €, güç 1 kapalı: DEĞİŞMEZ.   python3 yama48.py goster = sadece tablo"""
import os, py_compile, re, shutil, sqlite3, subprocess, sys, time
from bisect import bisect_right
from collections import defaultdict
F = os.environ.get("F", "/root/Volkano-Sinyal/vk_canli.py"); Y = os.environ.get("Y", "/root/vk_canli.yedek48"); K = os.environ.get("KD", "/root/Volkano-Sinyal/data/")
G = defaultdict(list); B = ((31, "0-30"), (46, "31-45"), (61, "46-60"), (76, "61-75"))
def ekle(g, dk, gs, f):
    b = next((u for u, _ in B if (dk or 0) < u), None)
    if b and not (gs is not None and gs <= 90): G[(g, b)].append(f >= 1)
s = sqlite3.connect(f"file:{K}iddaa_sinyal.db?mode=ro", uri=True)
for dk, g1, g2, h, a, gs in s.execute("SELECT dk,g1,g2,h,a,gol_sn FROM s WHERE tip='ana' AND h IS NOT NULL"): ekle("iddaa", dk, gs, h + a - g1 - g2)
u = sqlite3.connect(f"file:{K}ucuz_bot.db?mode=ro", uri=True); M, SK = defaultdict(list), defaultdict(list)
for t, iid, dk, g1, g2, h, a, d, r in u.execute("SELECT t,iid,dk,g1,g2,h,a,idd_dus,r FROM iz WHERE h IS NOT NULL AND sinyal LIKE 'Üst%'"): M[(iid, g1, g2)].append((t, dk or 0, h, a, d or 0, 9 if r is None else r))
for iid, t, g1, g2 in u.execute("SELECT iid,t,g1,g2 FROM skor ORDER BY iid,t"): SK[iid].append((t, g1 + g2))
for (iid, g1, g2), X in M.items():
    X.sort(); t0, dk, h, a = X[0][:4]; X = [x for x in X if x[0] - t0 <= 40]; n = len(X)
    if n < 2: continue
    L = SK.get(iid, []); i = bisect_right([z[0] for z in L], t0); gs = next((t - t0 for t, g in L[i:] if g > g1 + g2), None); f = h + a - g1 - g2
    if n >= 3: ekle("3", dk, gs, f); continue
    dus, dm = max(x[4] for x in X) > 0, min(x[5] for x in X); ekle("2h", dk, gs, f)
    if dk < 70 if dus else dk < 45 and dm >= .25: ekle("2", dk, gs, f)
# bugün açık olan dakikalar açık, kapalı olanlar kapalı kalır. Güç 2, 46 sonrası (oynanan örnek az): tüm güç 2'lerden, bugünkü gibi
ACIK = {("iddaa", 31): "iddaa", ("iddaa", 61): "iddaa", ("2", 31): "2", ("2", 46): "2", ("2", 61): "2h", ("2", 76): "2h", ("3", 31): "3", ("3", 46): "3"}
AD = {"iddaa": "iddaa sinyal", "2": "güç 2", "3": "güç 3+"}; T = {}; print(f"{'sinyal':13}{'dakika':8}{'maç':>5}{'1 gol geldi':>13}{'alt sınır':>11}")
for g in ("iddaa", "2", "3"):
    R = []
    for b, ad in B:
        x = G[(ACIK[(g, b)], b)] if (g, b) in ACIK else []; p = sum(x) / len(x) if x else 0
        alt = round(1 + (1.1 / p - 1) / .88 + .0049, 2) if p else None; R.append((b, alt, round(p, 2) if alt else None))
        print(f"{AD[g]:13}{ad:8}" + (f"{len(x):5}{100*p:12.0f}%{alt:11.2f}" if alt else "    kapalı (bugünkü gibi)"))
    T[g] = tuple(R)
if "goster" in sys.argv: sys.exit()
s = open(F, encoding="utf-8").read()
if "YAMA48" in s: sys.exit("zaten kurulu")
P = [(r"^G2_TABLO = \{.*$", lambda m: "G2_TABLO = " + repr(T) + "   # YAMA48: +0.5 Üst sınırları"),
     (r'cz = \(k\.get\("g1"\) or 0\) \+ \(k\.get\("g2"\) or 0\) \+ 1\.5', lambda m: m[0][:-3] + "0.5")]
for a, b in P:
    n = len(re.findall(a, s, flags=re.M))
    if n != 1: sys.exit(f"DUR: beklediğim satır {n} kez var, hiçbir şey değişmedi: {a[:40]}")
    s = re.sub(a, b, s, flags=re.M)
s = s.replace("+1.5 tablosu dışı (dk/grup)", "+0.5 tablosu dışı (dk/grup)")
shutil.copy2(F, Y); open(F, "w", encoding="utf-8").write(s)
try: py_compile.compile(F, doraise=True)
except Exception as e: shutil.copy2(Y, F); sys.exit(f"derleme hatası, geri alındı: {e}")
if "deneme" in sys.argv: sys.exit("deneme tamam")
t = time.strftime("%Y-%m-%d %H:%M:%S"); subprocess.run(["systemctl", "restart", "vk-canli"]); print("\nkuruldu, 40 sn kontrol...", flush=True); time.sleep(40)
c = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout
J = c("journalctl", "-u", "vk-canli", "--since", t, "--no-pager", "-o", "cat")
if c("systemctl", "is-active", "vk-canli").strip() != "active" or "Traceback" in J or "AKIŞ bağlı" not in J or "devam hatası" in J:
    print(J[-1200:]); shutil.copy2(Y, F); subprocess.run(["systemctl", "restart", "vk-canli"]); sys.exit("SORUN VAR -> eski bot geri yüklendi")
print("\n".join(x[:200] for x in J[-900:].split("\n"))); print("TAMAM · yedek", Y)
