"""TAM YEDEK (01.01, sunucu kapanıyor): kodlar, bütün veritabanları (çalışırken tutarlı kopya), servisler, cron, pm2, postgres -> /root/yedek/saha_yedek.tar.gz
Çalışan hiçbir şeyi durdurmaz/değiştirmez. İçinde token ve şifreler de var: SADECE kendi telefonuna/bilgisayarına indir, kimseyle paylaşma.
  python3 yedek.py baslat   ·   durum"""
import glob, hashlib, io, os, re, shutil, sqlite3, subprocess, sys, tarfile, time
KOK = os.environ.get("KOK", "/root"); Y = os.environ.get("Y", "/root/yedek"); H = Y + "/saha_yedek.tar.gz"; N = Y + "/ilerleme.txt"
ATLA = {"node_modules", "__pycache__", ".cache", ".npm", ".venv", "venv", "env", ".nvm", ".cargo", ".rustup", ".local", ".ssh", "lost+found", "snap", ".pytest_cache", "ms-playwright", "puppeteer"}
EK = [p for p in ("/opt", "/var/www", "/srv", "/etc/nginx") if os.path.isdir(p)] if KOK == "/root" else []


def yaz(s):
    s = time.strftime("%H:%M ", time.gmtime(time.time() + 10800)) + s; print(s, flush=True); open(N, "a").write(s + "\n")


def dosyalar():
    for kok in [KOK, *EK]:
        for d, A, F in os.walk(kok):
            A[:] = [a for a in A if a not in ATLA and os.path.join(d, a) != Y and not os.path.islink(os.path.join(d, a)) and not (d.endswith(".pm2") and a == "logs") and os.path.join(d, a) != "/root/tam_tarama/lib"]
            if d == "/opt": A[:] = [a for a in A if a not in ("google", "containerd")]
            for f in F:
                p = os.path.join(d, f)
                if os.path.islink(p) or not os.path.isfile(p) or f.endswith(("-wal", "-shm", "-journal", ".sock")): continue
                yield p


def sqlite_mi(p):
    try:
        with open(p, "rb") as f: return f.read(16) == b"SQLite format 3\0"
    except OSError: return False


def calis():
    os.makedirs(Y, exist_ok=True); os.chmod(Y, 0o700); open(N, "w").close(); L = list(dosyalar()); top = 0; DB = set()
    for p in L:
        try: top += os.path.getsize(p)
        except OSError: pass
        if sqlite_mi(p): DB.add(p)
    bos = shutil.disk_usage(Y).free; ed = max([os.path.getsize(p) for p in DB] or [0]); yaz(f"dosya {len(L)} · veritabanı {len(DB)} · toplam {top / 2 ** 20:.0f} MB (sıkışınca küçülür) · boş disk {bos / 2 ** 20:.0f} MB")
    if bos < ed + top * .6 + 500 * 2 ** 20: yaz("DUR: disk yetmeyebilir, yedek başlamadı. Bu satırları Claude'a at."); return
    if os.path.exists(H): os.replace(H, H + ".onceki")
    hata, t0, son = [], time.time(), time.time(); G = Y + "/gecici.db"; os.umask(0o077)
    with tarfile.open(H + ".yarim", "w:gz", compresslevel=4) as t:
        def metin(ad, komut):
            r = subprocess.run(komut, shell=True, capture_output=True); b = r.stdout; i = tarfile.TarInfo("sistem/" + ad); i.size = len(b); i.mtime = int(time.time()); t.addfile(i, io.BytesIO(b)); return len(b)
        if KOK == "/root":
            metin("crontab.txt", "crontab -l"); metin("paketler_apt.txt", "dpkg --get-selections"); metin("paketler_pip.txt", "pip list --format=freeze"); metin("pm2.json", "pm2 jlist"); metin("etkin_servisler.txt", "systemctl list-unit-files --state=enabled --no-legend"); metin("surumler.txt", "uname -a; python3 -V; node -v; psql --version; docker ps -a")
            if shutil.which("pg_dumpall"): n = metin("postgres.sql", "cd /tmp; sudo -u postgres pg_dumpall"); yaz(f"postgres yedeği {n / 2 ** 20:.1f} MB" if n else "postgres yedeği BOŞ (Claude'a söyle)")
            for p in glob.glob("/etc/systemd/system/**/*", recursive=True):
                if os.path.isfile(p) and not os.path.islink(p): t.add(p, "sistem/systemd/" + os.path.relpath(p, "/etc/systemd/system"))
        for k, p in enumerate(L, 1):
            try:
                if p in DB:
                    if os.path.exists(G): os.remove(G)
                    a = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=60); b = sqlite3.connect(G)
                    try: a.backup(b)
                    finally: a.close(); b.close()
                    t.add(G, p.lstrip("/"))
                else: t.add(p, p.lstrip("/"), recursive=False)
            except Exception as e:
                hata.append(f"{p}: {type(e).__name__} {str(e)[:60]}")
                if p in DB:
                    try: t.add(p, "HAM/" + p.lstrip("/"))
                    except Exception: pass
            if time.time() - son > 60: son = time.time(); yaz(f"{k}/{len(L)} dosya · {os.path.getsize(H + '.yarim') / 2 ** 20:.0f} MB")
    if os.path.exists(G): os.remove(G)
    yaz("yazıldı, sağlamlığı kontrol ediliyor..."); n = db = boz = 0
    with tarfile.open(H + ".yarim", "r:gz") as t:
        for m in t:
            n += 1
            if not m.isfile(): continue
            f = t.extractfile(m); bas = f.read(16)
            if bas == b"SQLite format 3\0":
                db += 1
                with open(G, "wb") as g: g.write(bas); shutil.copyfileobj(f, g, 2 ** 20)
                try:
                    c = sqlite3.connect(G); ok = c.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok"; c.close()
                except Exception: ok = False
                if not ok: boz += 1; hata.append("bozuk olabilir: " + m.name)
            else:
                while f.read(2 ** 20): pass
    if os.path.exists(G): os.remove(G)
    h = hashlib.sha256()
    with open(H + ".yarim", "rb") as f:
        for x in iter(lambda: f.read(2 ** 20), b""): h.update(x)
    os.replace(H + ".yarim", H); open(H + ".sha256", "w").write(h.hexdigest() + "  saha_yedek.tar.gz\n")
    if os.path.exists(H + ".onceki"): os.remove(H + ".onceki")
    for x in hata[:15]: yaz("UYARI " + x)
    yaz(f"{'YEDEK HAZIR' if not boz else 'YEDEK VAR AMA BOZUK DOSYA ÇIKTI'} · {os.path.getsize(H) / 2 ** 20:.0f} MB · {n} dosya, {db} veritabanı, sorunlu {len(hata)} · {(time.time() - t0) / 60:.0f} dk · {H}")


def durum():
    a = subprocess.run(["systemctl", "is-active", "saha-yedek"], capture_output=True, text=True).stdout.strip(); print("sürüyor" if a == "active" else "çalışmıyor (bitti ya da durdu)"); print(open(N).read()[-1800:] if os.path.exists(N) else "")
    if a == "failed": print(subprocess.run(["journalctl", "-u", "saha-yedek", "-n", "5", "--no-pager", "-o", "cat"], capture_output=True, text=True).stdout[-600:])


def baslat():
    if subprocess.run(["systemctl", "is-active", "-q", "saha-yedek"]).returncode == 0: print("zaten sürüyor"); return durum()
    subprocess.run(["systemctl", "reset-failed", "saha-yedek"], capture_output=True)
    r = subprocess.run(["systemd-run", "--unit=saha-yedek", "-p", "Nice=15", "-p", "IOSchedulingClass=best-effort", "-p", "IOSchedulingPriority=7", "-E", "HOME=/root", "-E", "PATH=" + os.environ["PATH"], sys.executable, "-u", os.path.abspath(__file__), "calis"], capture_output=True, text=True)
    if r.returncode: sys.exit("başlamadı: " + r.stderr[-300:])
    print("yedek başladı, geri planda sürüyor. İlk 90 saniye:", flush=True); time.sleep(90); durum()


if __name__ == "__main__": {"calis": calis, "durum": durum, "baslat": baslat}[sys.argv[1] if len(sys.argv) > 1 else "durum"]()
