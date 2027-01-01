"""Büyük yedekten telefona sığacak küçük yedek çıkarır. Büyük yedek olduğu gibi kalır, çalışan sisteme dokunmaz.
  python3 yedek_kucuk.py baslat   ·   python3 yedek_kucuk.py durum"""
import hashlib, lzma, os, re, subprocess, sys, tarfile, time
D = os.environ.get("YD", "/root/yedek"); A, B, L = D + "/saha_yedek.tar.gz", D + "/saha_kucuk.tar.xz", D + "/kucuk.log"
# küçük yedeğe GİRMEYENLER (büyük yedekte duruyorlar)
CIK = re.compile(r"(^|/)(sb_kilit\.jsonl|deger_kayit\.jsonl|test_tum\.jsonl|hiz\.jsonl|mac_skoru_kayit\.jsonl|mac_oncesi_tum\.zip|mac_oncesi_tum_arsiv\.dat|isitma\.log)$|/\.git/")


def yaz(s): open(L, "a").write(time.strftime("%H:%M ", time.gmtime(time.time() + 10800)) + s + "\n")


def calis():
    os.nice(19); os.umask(0o077); n = c = nb = cb = 0; AD = set(); t0 = son = time.time()
    with tarfile.open(A, "r|gz") as g, lzma.open(B + ".tmp", "wb", preset=2) as f, tarfile.open(fileobj=f, mode="w|") as k:
        for m in g:
            g.members = []; k.members = []
            if CIK.search(m.name): c += 1; cb += m.size; continue
            k.addfile(m, g.extractfile(m) if m.isreg() else None); AD.add(m.name); n += 1; nb += m.size
            if time.time() - son > 30: son = time.time(); yaz(f"{n} dosya · {nb >> 20} MB okundu")
    yaz("yazıldı, sağlamlığı kontrol ediliyor..."); s = 0
    with tarfile.open(B + ".tmp", "r|xz") as g:
        for m in g:
            g.members = []; s += 1
            if m.isreg():
                x = g.extractfile(m); o = 0
                while b := x.read(1 << 20): o += len(b)
                assert o == m.size, m.name
    assert s == n, (s, n); os.replace(B + ".tmp", B); h = hashlib.sha256()
    with open(B, "rb") as f:
        while b := f.read(1 << 20): h.update(b)
    open(B + ".sha256", "w").write(h.hexdigest() + "\n"); yaz(f"KÜÇÜK YEDEK HAZIR · {os.path.getsize(B) / 1048576:.0f} MB · {n} dosya · dışarıda kalan {c} dosya ({cb >> 20} MB) · {(time.time() - t0) / 60:.0f} dk\nkod: {h.hexdigest()}")


if __name__ == "__main__":
    k = sys.argv[1] if len(sys.argv) > 1 else "durum"
    if k == "calis":
        try: calis()
        except BaseException as e: yaz("HATA: " + repr(e)[:300]); raise
    elif k == "baslat":
        if not os.path.exists(A): sys.exit("büyük yedek yok: " + A)
        open(L, "w").close(); subprocess.Popen([sys.executable, os.path.abspath(__file__), "calis"], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print("BAŞLADI, geri planda. 5-10 dk sonra: python3 /root/yedek_kucuk.py durum")
    else: print("".join(open(L).readlines()[-5:]) if os.path.exists(L) else "başlamadı")
