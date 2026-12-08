"""İŞ KOŞUCU (09.12 kullanıcı: "geceleri yatmadan önce sana iş vereceğim, sen halledeceksin")
Claude'un çalıştığı ortam sunucuya doğrudan bağlanamıyor (gelen bağlantı yok), ama GitHub'a ikisi de erişiyor. Köprü:
  Claude  -> GitHub dalı `isler`        : isler/<id>.sh  (çalıştırılacak bash betiği; ilk satırlarda isteğe bağlı  # SURE=1800)
  sunucu  -> her 30 sn dalı okur, YENİ betiği /root/Volkano-Sinyal içinde çalıştırır (zaman aşımı, çıktı sınırı)
  sunucu  -> GitHub dalı `isler-sonuc`  : sonuc/<id>.txt (çıktı + çıkış kodu + süre) ve kosucu.json (canlılık)
Çalışma ağacına / ana dala dokunmaz (git plumbing, durum_rapor.py ile aynı yöntem). Aynı iş iki kez çalışmaz (/root/.is_kosucu/yapilan).
Durdurmak: touch /root/.is_kosucu/DUR   ·   Servis: systemd is-kosucu"""
import json
import os
import re
import subprocess
import time
from datetime import datetime, timezone

KOK = os.path.dirname(os.path.abspath(__file__))
EV = "/root/.is_kosucu"
YAPILAN = os.path.join(EV, "yapilan")
SONUC = os.path.join(EV, "sonuc")
DUR = os.path.join(EV, "DUR")
DAL_IS, DAL_SON = "isler", "isler-sonuc"
TUR, VARSAYILAN_SURE, MAX_SURE, MAX_CIKTI = 30, 1200, 4 * 3600, 400_000
ENV = dict(os.environ, GIT_AUTHOR_NAME="saha", GIT_AUTHOR_EMAIL="saha@localhost", GIT_COMMITTER_NAME="saha",
           GIT_COMMITTER_EMAIL="saha@localhost", GIT_TERMINAL_PROMPT="0")


def g(*a, inp=None, timeout=120):
    return subprocess.run(["git", *a], cwd=KOK, env=ENV, input=inp, capture_output=True, text=True, timeout=timeout)


def log(*a):
    print(datetime.now().strftime("%d.%m %H:%M:%S"), *a, flush=True)


def yapilan():
    try:
        return set(open(YAPILAN).read().split())
    except FileNotFoundError:
        return set()


def gonder(durum):
    """sonuc/*.txt (son 60) + kosucu.json -> isler-sonuc dalı (zorla, geçmişsiz)"""
    D = sorted(os.listdir(SONUC), key=lambda f: os.path.getmtime(os.path.join(SONUC, f)))[-60:]
    sat = []
    for f in D:
        b = g("hash-object", "-w", os.path.join(SONUC, f))
        if b.returncode == 0:
            sat.append(f"100644 blob {b.stdout.strip()}\t{f}")
    alt = g("mktree", inp="\n".join(sat) + ("\n" if sat else ""))
    kj = os.path.join(EV, "kosucu.json")
    json.dump(durum, open(kj, "w"), ensure_ascii=False, indent=1)
    kb = g("hash-object", "-w", kj)
    ust = g("mktree", inp=f"100644 blob {kb.stdout.strip()}\tkosucu.json\n040000 tree {alt.stdout.strip()}\tsonuc\n")
    cm = g("commit-tree", ust.stdout.strip(), "-m", f"sonuc {durum['at']}")
    p = g("push", "-f", "-q", "origin", f"{cm.stdout.strip()}:refs/heads/{DAL_SON}")
    if p.returncode:
        log("push hatası:", (p.stderr or p.stdout)[-300:])


def calistir(ad, betik):
    m = re.search(r"^#\s*SURE=(\d+)", betik, re.M)
    sure = min(int(m.group(1)), MAX_SURE) if m else VARSAYILAN_SURE
    yol = os.path.join(EV, "son_is.sh")
    open(yol, "w").write(betik)
    t0 = time.time()
    log(f"▶ {ad} başladı (zaman aşımı {sure} sn)")
    try:
        p = subprocess.run(["bash", yol], cwd=KOK, capture_output=True, text=True, timeout=sure)
        kod, cikti = p.returncode, (p.stdout or "") + ("\n--- stderr ---\n" + p.stderr if p.stderr else "")
    except subprocess.TimeoutExpired as e:
        kod, cikti = "ZAMAN_AŞIMI", ((e.stdout or b"").decode("utf-8", "ignore") if isinstance(e.stdout, bytes) else (e.stdout or ""))
    if len(cikti) > MAX_CIKTI:
        cikti = cikti[:MAX_CIKTI // 2] + "\n\n... (kesildi) ...\n\n" + cikti[-MAX_CIKTI // 2:]
    bas = (f"İŞ: {ad}\nbaşladı: {datetime.fromtimestamp(t0, timezone.utc).isoformat()[:19]}Z · süre {time.time() - t0:.0f} sn · "
           f"çıkış kodu {kod}\n{'=' * 60}\n")
    open(os.path.join(SONUC, ad.replace(".sh", "") + ".txt"), "w").write(bas + cikti)
    log(f"■ {ad} bitti · kod {kod} · {time.time() - t0:.0f} sn")
    return kod


def tur():
    f = g("fetch", "-q", "origin", f"+refs/heads/{DAL_IS}:refs/remotes/origin/{DAL_IS}")
    if f.returncode:
        return "fetch: " + (f.stderr or "")[-120:].strip()
    ls = g("ls-tree", "--name-only", f"origin/{DAL_IS}", "isler/")
    isler = sorted(x.split("/", 1)[1] for x in ls.stdout.split() if x.endswith(".sh"))
    Y = yapilan()
    yeni = [x for x in isler if x not in Y]
    for ad in yeni:
        if os.path.exists(DUR):
            break
        betik = g("show", f"origin/{DAL_IS}:isler/{ad}").stdout
        with open(YAPILAN, "a") as fh:                    # önce işaretle: çökse bile aynı iş tekrar çalışmasın
            fh.write(ad + "\n")
        kod = calistir(ad, betik)
        gonder({"at": datetime.now(timezone.utc).isoformat()[:19] + "Z", "son_is": ad, "son_kod": kod, "bekleyen": len(yeni)})
    return f"{len(isler)} iş · {len(yeni)} yeni"


def main():
    os.makedirs(SONUC, exist_ok=True)
    if not os.path.exists(YAPILAN):                       # ilk kurulum: dalda o an duran eski işleri çalıştırma
        g("fetch", "-q", "origin", f"+refs/heads/{DAL_IS}:refs/remotes/origin/{DAL_IS}")
        ls = g("ls-tree", "--name-only", f"origin/{DAL_IS}", "isler/")
        open(YAPILAN, "w").write("".join(x.split("/", 1)[1] + "\n" for x in ls.stdout.split() if x.endswith(".sh")))
    log("İŞ KOŞUCU başladı")
    son_kalp = 0
    while not os.path.exists(DUR):
        try:
            s = tur()
        except Exception as e:
            s = "HATA " + repr(e)[:200]
        if time.time() - son_kalp > 600:                  # 10 dk'da bir canlılık
            son_kalp = time.time()
            try:
                gonder({"at": datetime.now(timezone.utc).isoformat()[:19] + "Z", "durum": s})
            except Exception as e:
                log("kalp hatası", e)
        time.sleep(TUR)
    log("durduruldu (DUR dosyası)")


if __name__ == "__main__":
    main()
