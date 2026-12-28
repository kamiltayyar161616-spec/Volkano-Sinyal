"""NowGoal basketbol canlı veri (uygulama API'si, SADECE OKUR) — basketbol uzlaşısı için kaynak.
  lqlivechange.txt   : son saniyelerde değişen canlı maçlar  id^durum^süre^ev^dep^...
  lqanalysisheader   : maç başlığı (protobuf) — takım/lig adları, başlama
  lq1x2.aspx         : 2 yollu maç sonucu, ~23 büro  ad^id^açılış1^açılış2^canlı1^canlı2
  lqoverunder.aspx   : toplam sayı  ad^id^üstHK^çizgi^altHK^üstHK^çizgi^altHK  (HK oran: 0.85 = 1.85)
  python3 ng_basket.py kesif [saniye]   -> canlı maçları toplar, ad + oran örneği yazar"""
import gzip, io, re, sys, time, urllib.request, uuid

TXT = "http://txt.city007.net/phone/"
APK = "http://apk.city007.net/phone/"


def _get(url, post=False):
    h = {"User-Agent": "Nowgoal-a/ 4.6" if post else "okhttp/3.8.0", "Accept-Encoding": "gzip"}
    data = None
    if post:
        b = uuid.uuid4().hex
        h["Content-Type"] = f"multipart/form-data; boundary={b}"
        data = "".join(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n" for k, v in (("appname", "android_en"), ("from", "10"))) + f"--{b}--\r\n"
        data = data.encode()
    r = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(r, timeout=15) as f:
        x = f.read()
        if f.headers.get("Content-Encoding") == "gzip" or x[:2] == b"\x1f\x8b":
            x = gzip.decompress(x)
    return x


def canli_degisen():
    out = {}
    for s in _get(TXT + "lqscore/lqlivechange.txt").decode("utf-8", "replace").split("!"):
        p = s.split("^")
        if len(p) > 4 and p[0].isdigit():
            try:
                out[int(p[0])] = {"durum": p[1], "sure": p[2], "ev": int(p[3] or 0), "dep": int(p[4] or 0)}
            except ValueError:
                pass
    return out


def _pb_str(b, out, d=0):
    """protobuf içinden okunabilir metinleri topla (şema bilinmeden)"""
    i = 0
    while i < len(b) and d < 6:
        try:
            k, i = _varint(b, i)
        except IndexError:
            return
        t = k & 7
        if t == 0:
            _, i = _varint(b, i)
        elif t == 1:
            i += 8
        elif t == 5:
            i += 4
        elif t == 2:
            n, i = _varint(b, i)
            s = b[i:i + n]; i += n
            try:
                u = s.decode("utf-8")
                if u.isprintable() and u.strip():
                    out.append(u)
                    continue
            except UnicodeDecodeError:
                pass
            _pb_str(s, out, d + 1)
        else:
            return


def _varint(b, i):
    s = r = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7F) << s; s += 7
        if c < 0x80:
            return r, i


def baslik(mid):
    s = str(mid)
    b = _get(TXT + f"txt/lqanalysisheader/{s[0]}/{s[1:3]}/{s}.txt")
    L = []; _pb_str(b, L)
    return L


def oran_ms(mid):
    t = _get(APK + f"lq1x2.aspx?id={mid}&lang=4&ran={int(time.time()*1000)}", post=True).decode("utf-8", "replace")
    R = {}
    for s in t.split("!"):
        p = s.split("^")
        if len(p) >= 6:
            try:
                R[p[0]] = (float(p[4]), float(p[5]))
            except ValueError:
                pass
    return R


def oran_au(mid):
    t = _get(APK + f"lqoverunder.aspx?id={mid}&lang=4&ran={int(time.time()*1000)}", post=True).decode("utf-8", "replace")
    R = {}
    for s in t.split("!"):
        p = s.split("^")
        if len(p) >= 8:
            try:
                R[p[0]] = (float(p[6]), 1 + float(p[5]), 1 + float(p[7]))      # canlı çizgi, Üst, Alt (ondalık)
            except ValueError:
                pass
    return R


if __name__ == "__main__" and sys.argv[1:2] == ["kesif"]:
    sn = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    M = {}
    t0 = time.time()
    while time.time() - t0 < sn:
        try:
            M.update(canli_degisen())
        except Exception as e:
            print("livechange hata", e)
        time.sleep(5)
    print(f"{sn} sn'de görülen canlı maç: {len(M)}")
    for mid, x in list(M.items())[:12]:
        try:
            ad = baslik(mid)
        except Exception as e:
            ad = [f"başlık hata {e}"]
        try:
            ms = oran_ms(mid); au = oran_au(mid)
        except Exception as e:
            ms, au = {}, {}; print("oran hata", e)
        print(f"\n{mid} skor {x['ev']}-{x['dep']} süre {x['sure']} durum {x['durum']}")
        print("  başlık:", " | ".join(a for a in ad if re.search(r"[A-Za-z]", a))[:200])
        print(f"  MS büro {len(ms)}:", list(ms.items())[:3])
        print(f"  A/Ü büro {len(au)}:", list(au.items())[:3])
