"""BasketOracle yama 6 (30.12, kullanıcı onayı "Kur"): python3 kur6.py /root/sofa-proxy [--yeniden-baslatma]
1) Mix = %20 model + %80 piyasa  2) kazananda fark > 15 puan -> 'Piyasaya güven' uyarısı  3) maç toplamı sapması x1.2 (2149 maçta gerçek 18.2 / model 15.1)
Parça bulunamazsa hiçbir şey yazılmaz; site açılmazsa eski hal geri gelir."""
import glob, os, py_compile, re, shutil, subprocess, sys, time, urllib.request
D = sys.argv[1]; T = "--yeniden-baslatma" not in sys.argv
I, V = os.path.join(D, "templates/index.html"), os.path.join(D, "value_hunting_basket.py")
s, v = (open(p, encoding="utf-8").read() for p in (I, V))
if "bk-yama6" in s:
    sys.exit("zaten uygulanmış")
eksik = []


def deg(m, x, y, ad):
    if m.count(x) != 1:
        eksik.append(f"{ad} ({m.count(x)} adet)"); return m
    return m.replace(x, y)


s = deg(s, "const PZ_MIX = 0.5;                       // mix = %50 model + %50 piyasa",
        "const PZ_MIX = 0.2;                       // bk-yama6: mix = %20 model + %80 piyasa\nconst PZ_UYARI = 15;                      // kazananda model-piyasa farkı bu puanı geçerse uyarı", "mix")
s = deg(s, "Mix = %50 model + %50 piyasa.", "Mix = %20 model + %80 piyasa.", "mix notu")
s = deg(s, "  // handikap merdiveni: aynı çizgide model + piyasa + mix\n", """  if(var_ && d.ms && d.ms.p!=null && Math.abs(a.prob_home-d.ms.p)>PZ_UYARI){
    const pe=d.ms.p>=50;
    html+=`<div class="pz-uyari"><b>⚠️ Piyasaya güven</b> · Model ile piyasa ${Math.round(Math.abs(a.prob_home-d.ms.p))} puan ayrı. Piyasanın favorisi: <b>${pzE(pe?ev:dep)} %${Math.round(pe?d.ms.p:100-d.ms.p)}</b></div>`;
  }

  // handikap merdiveni: aynı çizgide model + piyasa + mix
""", "uyarı")
s = deg(s, "  .pz-not{", "  .pz-uyari{font-size:.72rem;line-height:1.45;color:var(--text);background:#e3b34118;border:1px solid #e3b34166;border-radius:8px;padding:8px 10px;margin-bottom:9px}\n  .pz-uyari b{color:var(--yellow)}\n  .pz-not{", "css")
v = deg(v, "    std_total = max(7.0, min(18.0, std_total_raw))\n",
        "    std_total = max(7.0, min(18.0, std_total_raw)) * 1.2   # bk-yama6: 2149 maçta gerçek sapma 18.2, model 15.1\n", "toplam sapması")
if eksik:
    sys.exit("DEĞİŞİKLİK YAPILMADI, bulunamayan parça: " + ", ".join(eksik))
Y = "/root/basketoracle_yedek6_" + time.strftime("%m%d%H%M%S") if T else D + "/yedek6"
os.makedirs(Y); shutil.copy2(I, Y + "/index.html"); shutil.copy2(V, Y + "/value_hunting_basket.py")


def geri(neden):
    shutil.copy2(Y + "/index.html", I); shutil.copy2(Y + "/value_hunting_basket.py", V)
    print("HATA:", neden, "-> eski hal geri yüklendi")


try:
    open(I, "w", encoding="utf-8").write(s); open(V, "w", encoding="utf-8").write(v)
    py_compile.compile(V, doraise=True)
except Exception as e:
    geri(e); sys.exit(1)
print("yama yazıldı · yedek:", Y)
if not T:
    sys.exit(0)
yb = lambda: subprocess.run(["systemctl", "restart", "sofa-proxy"], check=False)
yb(); ok = False
for _ in range(15):
    time.sleep(2)
    try:
        ok = "bk-yama6" in urllib.request.urlopen("http://127.0.0.1:5002/", timeout=5).read().decode()
    except Exception:
        continue
    if ok:
        break
if not ok:
    geri("site cevap vermedi"); yb(); sys.exit(1)
print("TAMAM · sofa-proxy yeniden başladı")
