"""BasketOracle yama 5 (30.12) kurulumu: python3 kur.py /root/sofa-proxy [--yeniden-baslatma]
1) handikap işareti + 'Handikap Ev' etiketi  2) Maç sonucu %100 (beraberlik payı 1 ve 2'ye oranıyla dağıtılır)  3) PİYASA tablosu
Model dosyası (value_hunting_basket.py) DEĞİŞMEZ. Parça bulunamazsa hiçbir şey yazılmaz; site açılmazsa eski hal geri gelir."""
import glob, os, py_compile, re, shutil, subprocess, sys, time, urllib.request
K = os.path.dirname(os.path.abspath(__file__)); D = sys.argv[1]; T = "--yeniden-baslatma" not in sys.argv
I, A, P = (os.path.join(D, x) for x in ("templates/index.html", "app.py", "piyasa.py"))
oku = lambda p: open(p, encoding="utf-8").read()
s, a = oku(I), oku(A)
if "bk-piyasa-yama5" in s or "/api/piyasa" in a:
    sys.exit("zaten uygulanmış")
eksik = []


def deg(m, x, y, ad):
    if m.count(x) != 1:
        eksik.append(f"{ad} ({m.count(x)} adet)"); return m
    return m.replace(x, y)


s = deg(s, "  /* ── RAPOR MODAL ── */", oku(K + "/parca.css") + "\n  /* ── RAPOR MODAL ── */", "css")
s = deg(s, "function renderAnalysis(mid, a){", oku(K + "/parca.js") + "function renderAnalysis(mid, a){", "renderAnalysis")
s = deg(s, """  const hcapSign = sysHcapLine != null
    ? (sysHcapLine >= 0 ? '+' : '') + sysHcapLine
    : null;""", """  const hcapSign = sysHcapLine != null ? pzIs(Math.round(-sysSpread*10)/10) : null;""", "handikap etiketi")
m = re.findall(r"  let hcapHtml='';\n  if\(a\.handicap_lines && a\.handicap_lines\.length\)\{\n.*?\n    hcapHtml\+='</div>';\n  \}\n", s, re.S)
if len(m) == 1:
    s = s.replace(m[0], "  const hcapHtml = `<div id=\"pz-${mid}\"></div>`;\n")
else:
    eksik.append("handikap bölümü")
son = re.findall(r"  panel\.innerHTML = sysPredHtml \+ [^\n]*hcapHtml[^\n]*;\n", s)
if len(son) == 1:
    s = s.replace(son[0], son[0] + "  pzYukle(mid, a);\n")
else:
    eksik.append("panel.innerHTML")
a = deg(a, "        # Fair (model) oranları\n", """        # yama5: basketbolda beraberlik yok, payı 1 ve 2'ye oranıyla dağıtılır (toplam %100)
        if result.get("prediction") in ("1", "2"):
            _top = result["prob_home"] + result["prob_away"]
            if _top > 0:
                result["prob_home"] = round(result["prob_home"] / _top * 100, 1)
                result["prob_away"] = round(100 - result["prob_home"], 1)
                result["prob_draw"] = 0.0

        # Fair (model) oranları
""", "app.py fair oran")
a = deg(a, '@app.route("/api/ping")\n', '''@app.route("/api/piyasa/<mid>")
def api_piyasa(mid):
    try:
        import piyasa
        return jsonify(piyasa.piyasa(mid, request.args.get("ev", ""), request.args.get("dep", ""), request.args.get("ko", 0, type=int)))
    except Exception:
        print(f"[piyasa] HATA:\\n{traceback.format_exc()}")
        return jsonify({"var": False, "neden": "sunucu hatası"})


@app.route("/api/ping")
''', "app.py ping")
if eksik:
    sys.exit("DEĞİŞİKLİK YAPILMADI, bulunamayan parça: " + ", ".join(eksik))

Y = "/root/basketoracle_yedek_" + time.strftime("%m%d%H%M%S") if T else D + "/yedek"
os.makedirs(Y); shutil.copy2(I, Y + "/index.html"); shutil.copy2(A, Y + "/app.py")


def geri(neden):
    shutil.copy2(Y + "/index.html", I); shutil.copy2(Y + "/app.py", A)
    print("HATA:", neden, "-> eski hal geri yüklendi")


try:
    open(I, "w", encoding="utf-8").write(s); open(A, "w", encoding="utf-8").write(a); shutil.copy(K + "/piyasa.py", P)
    py_compile.compile(A, doraise=True); py_compile.compile(P, doraise=True)
except Exception as e:
    geri(e); sys.exit(1)
print("yama yazıldı · yedek:", Y)
if not T:
    sys.exit(0)

birim = None
for f in glob.glob("/etc/systemd/system/*.service"):
    t = open(f, errors="replace").read()
    if re.search(re.escape(D.rstrip("/")) + r"(?![\w-])", t):
        birim = os.path.basename(f); break
if not birim:
    geri("servis adı bulunamadı"); sys.exit(1)
yb = lambda: subprocess.run(["systemctl", "restart", birim], check=False)
port = (re.search(r"(?::|PORT=)(\d{4,5})\b", t) or [0, "5002"])[1]
yb(); ok = False
for _ in range(15):
    time.sleep(2)
    try:
        ok = "bk-piyasa-yama5" in urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5).read().decode() and \
             b"var" in urllib.request.urlopen(f"http://127.0.0.1:{port}/api/piyasa/0", timeout=25).read()
    except Exception as e:
        hata = e; continue
    if ok:
        break
if not ok:
    geri("site cevap vermedi"); yb(); sys.exit(1)
print(f"TAMAM · {birim} yeniden başladı · port {port}")
