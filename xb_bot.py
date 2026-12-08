"""1xBet OTOMATİK BOT (08.12 kullanıcı) — KULLANICININ TELEFONUNDA (Termux) çalışır, sunucuda değil.
SAHA 'İddaa Sinyal' sekmesinin ANA (çalışan parametre) sinyallerini okur, 1xBet'te o takımın 'Takım Toplam Gol Üst' bahsini
kullanıcının kendi oturumuyla anında oynar. Deneme (kanıtlanmamış) sinyaller OYNANMAZ.

Kurulum (Termux):
  pkg install -y python && pip install requests && curl -o ~/xb_bot.py http://178.104.193.71:8080/iddaa-sinyal/bot.py
  ~/bet.curl : 1xBet'te elle yapılan bir canlı bahsin isteği (Chrome DevTools > Network > bahis isteği > Copy as cURL (bash))
Çalıştırma:
  BASE=https://1xbet-adresin python ~/xb_bot.py kontrol     # kurulum testi: oturum dosyası, canlı liste, pazar bulma (bahis YOK)
  BASE=https://1xbet-adresin python ~/xb_bot.py             # gerçek mod
  Durdurmak: Ctrl+C ya da  touch ~/xbbot.stop
Güvenlik: bahis 25 ₺ sabit, günde en çok MAX_GUN bahis, 1xBet oranı sinyalin 'en az oran'ından düşükse oynamaz,
1xBet'teki skor sinyalin skoruyla aynı değilse (gol olmuş) oynamaz, sinyal 120 sn'den eskiyse oynamaz."""
import difflib
import json
import os
import re
import shlex
import sys
import time
import unicodedata
from datetime import datetime

import requests

BASE = os.environ.get("BASE", "").rstrip("/")
SAHA = os.environ.get("SAHA", "http://178.104.193.71:8080")
TUTAR = float(os.environ.get("TUTAR", "25"))
MAX_GUN = int(os.environ.get("MAX_GUN", "10"))
MAX_YAS = int(os.environ.get("MAX_YAS", "120"))
TUR_SN = 4
EV = os.path.expanduser("~")
CURL = os.path.join(EV, "bet.curl")
KAYIT = os.path.join(EV, "xbbot_kayit.json")
DUR = os.path.join(EV, "xbbot.stop")
# 1xBet pazar kodları: Bireysel Toplam 1 = G15 (T11 Üst, T12 Alt) · Bireysel Toplam 2 = G62 (T13 Üst, T14 Alt)
PAZAR = {1: (15, 11), 2: (62, 13)}


def log(*a):
    s = datetime.now().strftime("%d.%m %H:%M:%S") + " " + " ".join(str(x) for x in a)
    print(s, flush=True)
    with open(os.path.join(EV, "xbbot.log"), "a") as f:
        f.write(s + "\n")


def curl_oku():
    """Copy as cURL (bash) -> url, başlıklar, gövde (dict)"""
    if not os.path.exists(CURL):
        raise SystemExit(f"❌ {CURL} yok — 1xBet bahis isteğini 'Copy as cURL (bash)' ile bu dosyaya kaydet")
    t = open(CURL).read().replace("\\\n", " ").replace("^\n", " ")
    if not t.lstrip().startswith("curl"):                   # telefondan (Eruda): 1. satır adres, kalanı JSON gövde; çerez ~/bet.cookie
        sat = t.strip().split("\n", 1)
        if len(sat) < 2:
            raise SystemExit("❌ bet.curl biçimi: 1. satır bahis adresi, sonraki satır(lar) istek gövdesi (JSON)")
        H = {"Content-Type": "application/json", "Accept": "application/json, text/plain, */*", "X-Requested-With": "XMLHttpRequest",
             "User-Agent": S.headers["User-Agent"]}
        ck = os.path.join(EV, "bet.cookie")
        if os.path.exists(ck):
            H["Cookie"] = open(ck).read().strip().strip('"')
        try:
            g = json.loads(sat[1].strip())
        except ValueError:
            raise SystemExit("❌ gövde JSON değil — Eruda'da isteğin 'Request Payload / Body' kısmını kopyala")
        u = sat[0].strip()
        H["Origin"] = "/".join(u.split("/")[:3]); H["Referer"] = H["Origin"] + "/tr/live"
        return u, H, g
    p = shlex.split(t)
    url, H, veri = None, {}, None
    i = 0
    while i < len(p):
        a = p[i]
        if a in ("-H", "--header"):
            k, _, v = p[i + 1].partition(":"); H[k.strip()] = v.strip(); i += 2; continue
        if a in ("-b", "--cookie"):
            H["Cookie"] = p[i + 1]; i += 2; continue
        if a in ("--data-raw", "--data", "-d", "--data-binary"):
            veri = p[i + 1]; i += 2; continue
        if a.startswith("http"):
            url = a
        i += 1
    if not url or not veri:
        raise SystemExit("❌ bet.curl içinde adres ya da gövde bulunamadı (bahis isteğini kopyaladığından emin ol)")
    H.pop("Content-Length", None); H.pop("content-length", None)
    try:
        g = json.loads(veri)
    except ValueError:
        raise SystemExit("❌ bahis gövdesi JSON değil — doğru isteği (bahis yapma isteği) kopyaladığından emin ol")
    return url, H, g


def anahtar(d, ad):
    """büyük/küçük harf duyarsız anahtar bul"""
    for k in d:
        if k.lower() == ad.lower():
            return k
    return None


def nz(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(fc|sc|cf|ac|afc|fk|sk|club|cd|ud|u19|u21|u23|\(u19\)|\(u21\))\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def benz(a, b):
    a, b = nz(a), nz(b)
    if not a or not b:
        return 0
    if a in b or b in a:
        return 0.95
    return difflib.SequenceMatcher(None, a, b).ratio()


S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"})


def canli_liste():
    r = S.get(f"{BASE}/LiveFeed/Get1x2_VZip?sports=1&count=1000&lng=tr&mode=4&getEmpty=true&noFilterBlockEvent=true", timeout=10)
    return (r.json() or {}).get("Value") or []


def skor(v):
    fs = ((v.get("SC") or {}).get("FS") or {})
    return int(fs.get("S1") or 0), int(fs.get("S2") or 0)


def mac_bul(L, s):
    ev, dep = (s["mac"].split(" - ", 1) + [""])[:2]
    en, ep = None, 0
    for v in L:
        p = benz(ev, v.get("O1")) + benz(dep, v.get("O2"))
        if p > ep:
            en, ep = v, p
    return en if en and ep >= 1.35 else None


def pazar(gid, tno, cizgi):
    r = S.get(f"{BASE}/LiveFeed/GetGameZip?id={gid}&lng=tr&isSubGames=true&GroupEvents=true&countevents=500&grMode=4", timeout=10)
    v = (r.json() or {}).get("Value") or {}
    G, T = PAZAR[tno]
    for ge in v.get("GE") or []:
        if ge.get("G") != G:
            continue
        for sat in ge.get("E") or []:
            for e in sat:
                if e.get("T") == T and abs(float(e.get("P") or 0) - cizgi) < 1e-6 and not e.get("B"):
                    return float(e["C"]), v
    return None, v


def bahis_yap(url, H, govde, gid, tno, cizgi, oran):
    g = json.loads(json.dumps(govde))
    ek = anahtar(g, "Events")
    if not ek or not g[ek]:
        raise RuntimeError("bahis gövdesinde Events yok")
    e = g[ek][0]
    for ad, val in (("GameId", gid), ("Type", PAZAR[tno][1]), ("Coef", oran), ("Param", cizgi)):
        k = anahtar(e, ad)
        if k is None:
            raise RuntimeError(f"Events içinde {ad} alanı yok")
        e[k] = val
    for ad in ("Summ", "Sum", "Amount"):
        k = anahtar(g, ad)
        if k:
            g[k] = str(int(TUTAR)) if isinstance(g[k], str) else TUTAR
            break
    else:
        raise RuntimeError("tutar alanı (Summ) bulunamadı")
    r = requests.post(url, headers=H, data=json.dumps(g), timeout=15)
    try:
        j = r.json()
    except ValueError:
        j = {"ham": r.text[:300]}
    ok = r.status_code == 200 and (j.get("Success") is True or (j.get("Value") and not j.get("Error")))
    return ok, r.status_code, j


def kayit_oku():
    try:
        return json.load(open(KAYIT))
    except Exception:
        return {}


def kayit_yaz(K):
    json.dump(K, open(KAYIT, "w"), ensure_ascii=False, indent=1)


def sinyaller():
    r = requests.get(f"{SAHA}/iddaa-sinyal/bot.json", timeout=8)
    return r.json().get("sinyal") or []


def kontrol():
    url, H, g = curl_oku()
    ek = anahtar(g, "Events")
    log("✅ bet.curl okundu ·", url.split("?")[0], "· alanlar:", list(g.keys())[:12], "· Events:", list((g[ek] or [{}])[0].keys()) if ek else "YOK")
    L = canli_liste()
    log(f"✅ 1xBet canlı futbol maçı: {len(L)}")
    n = 0
    for v in L[:40]:
        for tno in (1, 2):
            o, _ = pazar(v["I"], tno, skor(v)[tno - 1] + 0.5)
            if o:
                log(f"   {v.get('O1')} - {v.get('O2')} {skor(v)} · Takım {tno} Toplam Üst {skor(v)[tno - 1] + 0.5} @{o}")
                n += 1
        if n >= 4:
            break
    log("✅ pazar bulma çalışıyor" if n else "⚠️ Takım Toplam pazarı bulunamadı — bana çıktıyı gönder")
    log(f"SAHA sinyal okuma: {len(sinyaller())} aktif ana sinyal · kurulum tamam, gerçek mod için 'kontrol' yazmadan çalıştır")


def calis():
    url, H, govde = curl_oku()
    log(f"BOT başladı · {BASE} · bahis {TUTAR:g} ₺ · günde en çok {MAX_GUN} · sadece ANA sinyaller")
    K = kayit_oku()
    while not os.path.exists(DUR):
        try:
            gun = datetime.now().strftime("%Y-%m-%d")
            bugun = sum(1 for x in K.values() if x.get("gun") == gun and x.get("durum") == "oynandı")
            for s in sinyaller():
                k = s["key"]
                if k in K and K[k].get("durum") in ("oynandı", "atla", "hata"):
                    continue
                if s["yas"] > MAX_YAS:
                    K[k] = {"gun": gun, "durum": "atla", "neden": f"sinyal eski ({s['yas']} sn)"}; continue
                if bugun >= MAX_GUN:
                    K[k] = {"gun": gun, "durum": "atla", "neden": "günlük limit"}; log("⛔ günlük limit doldu", s["mac"]); continue
                L = canli_liste()
                v = mac_bul(L, s)
                if not v:
                    K.setdefault(k, {"gun": gun, "durum": "aranıyor"}); log("… 1xBet'te maç bulunamadı", s["mac"]); continue
                if skor(v) != (s["g1"], s["g2"]):
                    K[k] = {"gun": gun, "durum": "atla", "neden": f"1xBet skoru {skor(v)} ≠ sinyal {s['g1']}-{s['g2']}"}
                    log("⛔ skor değişmiş, oynanmadı", s["mac"], skor(v)); continue
                oran, _ = pazar(v["I"], s["tno"], s["cizgi"])
                if not oran:
                    K.setdefault(k, {"gun": gun, "durum": "aranıyor"}); log("… pazar kapalı/yok", s["mac"]); continue
                if oran < s["min_oran"]:
                    K[k] = {"gun": gun, "durum": "atla", "neden": f"oran {oran} < en az {s['min_oran']}"}
                    log(f"⛔ oran düşük {oran} < {s['min_oran']}", s["mac"]); continue
                ok, kod, j = bahis_yap(url, H, govde, v["I"], s["tno"], s["cizgi"], oran)
                K[k] = {"gun": gun, "durum": "oynandı" if ok else "hata", "mac": s["mac"], "bahis": f"Takım {s['tno']} Toplam Üst {s['cizgi']}",
                        "oran": oran, "tutar": TUTAR, "kod": kod, "cevap": str(j)[:300], "t": int(time.time())}
                log(("✅ OYNANDI " if ok else "❌ BAHİS HATASI ") + f"{s['mac']} · {s['takim']} Takım {s['tno']} Toplam Üst {s['cizgi']} @{oran} · {TUTAR:g} ₺ · {kod} {str(j)[:200]}")
                if ok:
                    bugun += 1
                elif kod in (401, 403) or "auth" in str(j).lower() or "session" in str(j).lower():
                    log("❌ oturum düşmüş olabilir — 1xBet'e tekrar gir, yeni bahis isteğini bet.curl'e kaydet, botu yeniden başlat")
            kayit_yaz(K)
        except Exception as ex:
            log("tur hatası:", repr(ex)[:200])
        time.sleep(TUR_SN)
    log("durduruldu (xbbot.stop)")


if __name__ == "__main__":
    if not BASE.startswith("http"):
        raise SystemExit("❌ BASE ayarla: BASE=https://1xbet-adresin python ~/xb_bot.py")
    kontrol() if sys.argv[1:2] == ["kontrol"] else calis()
