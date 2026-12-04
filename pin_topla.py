"""PİNNACLE TOPLAYICI — TELEFONDA (Termux) çalışır (03.12.2026 kullanıcı: Pinnacle'ın bütün pazarları, maç öncesi + canlı).
Pinnacle'ın kendi sitesinin kullandığı açık oran adreslerini telefonun bağlantısından okur, sıkıştırıp SAHA sunucusuna gönderir.
Sunucu: /pin_al (jeton: ~/.pin_token). Bahis yok, giriş yok — sadece herkese açık oranlar.
  Kurulum (Termux, bir kez):  ssh root@178.104.193.71 cat /root/Volkano-Sinyal/data/pin_token > ~/.pin_token
                               ssh root@178.104.193.71 cat /root/Volkano-Sinyal/pin_topla.py > ~/pin_topla.py
  Çalıştır:                   termux-wake-lock; python ~/pin_topla.py
Maç öncesi tüm pazarlar 120 sn'de, canlı 20 sn'de bir."""
import gzip, json, os, sys, time, urllib.request
from datetime import datetime

BASE = "https://guest.api.arcadia.pinnacle.com/0.1"
SUNUCU = os.environ.get("PIN_SUNUCU", "http://178.104.193.71:8080/pin_al")
JETON = open(os.path.expanduser("~/.pin_token")).read().strip()
H = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36",
     "Accept": "application/json", "Referer": "https://www.pinnacle.com/", "Origin": "https://www.pinnacle.com"}
ONU_SN, CANLI_SN = 120, 20


def log(*a):
    print(datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def al(yol):
    r = urllib.request.urlopen(urllib.request.Request(BASE + yol, headers=H), timeout=30)
    return json.loads(r.read())


def gonder(tur, veri):
    b = gzip.compress(json.dumps(veri, separators=(",", ":")).encode())
    r = urllib.request.urlopen(urllib.request.Request(f"{SUNUCU}?tur={tur}", data=b, method="POST",
                               headers={"X-Token": JETON, "Content-Type": "application/json", "Content-Encoding": "gzip"}), timeout=60)
    return r.status, len(b)


def topla(tur):
    t = time.time()
    if tur == "canli":
        M = al("/sports/29/matchups/live")
        K = al("/sports/29/markets/live/straight?primaryOnly=false")
    else:
        M = al("/sports/29/matchups?withSpecials=false")
        K = al("/sports/29/markets/straight?primaryOnly=false")
    return {"t": t, "matchups": M, "markets": K}


def kol(tur, ara):
    """04.12: canlı ve maç öncesi ayrı kollarda — büyük maç öncesi bülteni gönderilirken canlı beklemesin"""
    hata = 0
    while True:
        t0 = time.time()
        try:
            v = topla(tur)
            st, n = gonder(tur, v)
            log(f"{tur}: maç {len(v['matchups'])} · pazar {len(v['markets'])} · gönderildi {n // 1024} KB · {st} · {time.time() - t0:.0f} sn")
            hata = 0
        except Exception as e:
            hata += 1
            log(f"{tur} HATA {type(e).__name__}: {str(e)[:150]}")
            time.sleep(min(60, 5 * hata))
        time.sleep(max(2, ara - (time.time() - t0)))


def main():
    import threading
    log("Pinnacle toplayıcı başladı ·", SUNUCU)
    threading.Thread(target=kol, args=("onu", ONU_SN), daemon=True).start()
    kol("canli", CANLI_SN)


if __name__ == "__main__":
    main()
