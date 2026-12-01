"""Bingo 75+ Pinnacle KESKİN düşüş -> GERÇEK iddaa kuponu (01.12.2026 kullanıcı: 50 ₺, durma limiti yok, durdur deyince durur).
bingo.py keskin sinyalde data/bingo/emir.jsonl'e emir yazar (keskin05 = mevcut skor Üst +0.5, keskin = düşen seçeneğin kendisi).
Bu servis emirleri okur, iddaa canlı bülteninden pazarı/seçeneği bulur, güncel oranı kontrol eder ve kupon_oyna_api ile oynar.
Çalışma klasörü /root/iddaa-bot olmalı (kupon_oyna_api.py ve iddaa_oturum.json orada).
Kurallar: emir en fazla 30 sn eski · pazar açık (s=1) · güncel oran ≥ 1.20 · aynı maç+seçenek bir kez · pazar kapalı/kilitliyse 6 sn arayla 30 sn'ye kadar tekrar.
Sonuçlar data/bingo/gercek.jsonl (sayfa buradan okur)."""
import json, os, sys, threading, time
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.getcwd())
import requests
import kupon_oyna_api as KOA

KOK = os.path.dirname(os.path.abspath(__file__))
EMIR = os.path.join(KOK, "data", "bingo", "emir.jsonl")
SONUC = os.path.join(KOK, "data", "bingo", "gercek.jsonl")
DURUM = os.path.join(KOK, "data", "bingo", "gercek_ofset.json")
TR = ZoneInfo("Europe/Istanbul")
LISTE_URL = "https://betslipv2.iddaa.com/played-betslips-and-pendings?page=1&limit=15"
RED_TEKRAR_SURE = 90          # 01.12: iddaa kuponu oluşturmazsa (MBS reddi) sinyalden sonra 90 sn'ye kadar yeniden dene
_kilit = threading.Lock()
TUTAR, MIN_ORAN, MAX_YAS, TEKRAR_SN, TEKRAR_SURE = 50, 1.20, 30, 4, 60     # 01.12: kapalı/kilitli pazarda 4 sn arayla 60 sn tekrar
IDD_DUSMUS, MAX_GECIKME = 0.02, 30   # 01.12 ölçüm (bingo_zaman): iddaa bizden önce %2+ düşürmüşse 1/6 tuttu, ROI -79% -> oynanmaz; Pinnacle kaydı 30 sn'den eskiyse oynanmaz
SOV_BEKLE = 60          # 01.12: iddaa tek A/Ü pazarının çizgisi REST'te geç güncelleniyor — en fazla 60 sn beklenir (skor/çizgi kontrolü sürer)
KOA.TUTAR = TUTAR
# 01.12: kupon_oyna_api'nin canlı bülteni (type=0) sadece ana Alt/Üst çizgisini içeriyor — Üst 4.5/5.5/6.5 gibi çizgiler orada yok
# ("pazar/seçenek bültende yok"). Bingo'nun okuduğu tam canlı bülten (type=1) önce aranır, sonra eskisi.
BULTENLER = tuple(u for u in ("https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=1&version=0", KOA.BULTEN_CANLI, getattr(KOA, "BULTEN_NORMAL", None)) if u)


DETAY = "https://sportsbookv2.iddaa.com/sportsbook/event/{}"


def _detay(eid):
    """01.12: maç detayı TÜM Alt/Üst çizgilerini içerir (bültende sadece ana çizgi var, o da gecikmeli)"""
    try:
        d = requests.get(DETAY.format(int(eid)), headers=KOA.H, timeout=10).json().get("data") or {}
    except Exception as ex:
        log("maç detayı okunamadı:", type(ex).__name__); return []
    if not d.get("m"):
        return []
    d.setdefault("i", int(eid))
    return [d]


def _eventler(eid=None):
    if eid is not None:
        yield "detay", _detay(eid)
    for u in BULTENLER:
        try:
            yield u, requests.get(u, headers=KOA.H, timeout=15).json()["data"]["events"]
        except Exception as ex:
            log("bülten okunamadı:", u[-40:], type(ex).__name__)


def guncel_veri(eid, mid, ono):
    """kupon_oyna_api.guncel_veri'nin aynısı ama tüm bültenlerde arar (biri bulamazsa diğerine geçer)"""
    for u, E in _eventler(eid):
        for e in E:
            if e.get("i") != int(eid):
                continue
            for m in e.get("m", []):
                if m.get("i") != int(mid):
                    continue
                for o in m.get("o", []):
                    if o.get("no") == int(ono) and e.get("v") is not None and m.get("v") is not None:
                        return {"ev": e["v"], "mv": m["v"], "odd": o.get("odd"), "wodd": o.get("wodd") or o.get("odd"),
                                "ms": m.get("s"), "canli": True, "mac": f"{e.get('hn')} - {e.get('an')}"}
    return None


KOA.guncel_veri = guncel_veri


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def yaz(d):
    with _kilit, open(SONUC, "a") as f:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")


def kuponlarim():
    c = KOA.oturum_yukle()
    h = dict(KOA.H); h["Authorization"] = "Bearer " + c.get("at", "")
    return requests.get(LISTE_URL, headers=h, cookies=c, timeout=15).json()["data"]["bs"]["b"]


def olustu_mu(eid, ono, t_gon):
    """iddaa 'isSuccess' sadece iletildi demek; kupon MBS'de oluştu mu Kuponlarım'dan bakılır (m7_bot ile aynı yöntem)"""
    for _ in range(3):
        try:
            for b in kuponlarim():
                if (b.get("crdl") or 0) / 1000 < t_gon - 10:
                    continue
                if any((m.get("ld") or {}).get("eid") == int(eid) and (m.get("ld") or {}).get("on") == int(ono) for m in b.get("mc") or []):
                    return b
            return None
        except Exception as ex:
            log("Kupon listesi okunamadı:", type(ex).__name__); time.sleep(8)
    return "bilinmiyor"


def takip(em, t_gon, ono, odd):
    """gönderildikten 20 sn sonra kontrol; oluşmadıysa (iddaa reddi) süre dolmadıysa yeniden oyna"""
    while True:
        time.sleep(20)
        b = olustu_mu(em["eid"], ono, t_gon)
        if b == "bilinmiyor":
            yaz(dict(em, durum="GÖNDERİLDİ (onay öğrenilemedi)", gonderilen=odd, tutar=TUTAR, at=time.time())); return
        if b:
            log(f"  OLUŞTU {em['mac']} {em['sec']} @{b.get('to')} bsid={b.get('bsid')}")
            yaz(dict(em, durum="OLUŞTU", gonderilen=b.get("to") or odd, bsid=b.get("bsid"), tutar=TUTAR, at=time.time())); return
        log(f"  RED: iddaa kuponu oluşturmadı {em['mac']} {em['sec']}")
        if time.time() - em["t"] > RED_TEKRAR_SURE:
            yaz(dict(em, durum="RED (iddaa kupon oluşturmadı)", gonderilen=odd, tutar=TUTAR, at=time.time())); return
        durum, odd2, ono2 = oyna(em)
        if durum != "GÖNDERİLDİ":
            yaz(dict(em, durum=f"RED, tekrar: {durum}", gonderilen=odd2, tutar=TUTAR, at=time.time())); return
        log(f"  tekrar gönderildi @{odd2}")
        t_gon, ono, odd = time.time(), ono2, odd2


def secenek_bul(eid, sec):
    """maç detayı/bültenlerde (eid) seçeneği bul: (mid, ono, oran, pazar_durum, mn, cn).
    01.12: iddaa canlıda TEK Alt/Üst pazarı tutup çizgisini kaydırıyor; REST soketten geride kalabilir.
    Pazar var ama çizgi farklıysa ("SOV", o anki REST çizgisi) döner -> oyna() REST yetişene kadar bekler."""
    fark = None
    for _u, E in _eventler(eid):
        r = _secenek(E, eid, sec)
        if r and r[0] == "SOV":
            fark = fark or r
        elif r:
            return r
    return fark


def _secenek(E, eid, sec):
    for e in E:
        if e.get("i") != int(eid):
            continue
        a, b = sec.split(" ", 1)
        sov_fark = None
        for m in e.get("m", []):
            st = m.get("st")
            if a == "MS" and st == 4:
                ad = {"1": ("1",), "X": ("X", "0"), "2": ("2",)}[b]
                mn = "Maç Sonucu"
            elif a in ("Üst", "Alt") and st == 14 and m.get("sov") is not None:
                if abs(float(m["sov"]) - float(b)) > 1e-9:
                    sov_fark = m["sov"]
                    continue
                ad = (a,)
                mn = sec
            else:
                continue
            for o in m.get("o", []):
                if str(o.get("n")) in ad:
                    return m["i"], o.get("no"), o.get("odd"), m.get("s"), mn, e.get("cn") or ""
        return ("SOV", sov_fark) if sov_fark is not None else None
    return None


def skor_simdi(eid):
    """maç detayından anlık skor 'g1-g2' (okunamazsa None)"""
    try:
        d = requests.get(DETAY.format(int(eid)), headers=KOA.H, timeout=10).json().get("data") or {}
        sc = d.get("sc") or {}
        return f"{int(sc['ht']['c'])}-{int(sc['at']['c'])}"
    except Exception:
        return None


def oyna(em):
    key = f"{em['eid']}|{em['sec']}"
    bas = time.time()
    for _tur in range(25):                              # en fazla 25 deneme (≈75 sn) — sonsuz döngü olmaz
        sk = skor_simdi(em["eid"])                      # 01.12 GÜVENLİK: sinyalden sonra gol olduysa çizgi anlamını yitirir — oynanmaz
        if sk and em.get("skor") and sk != em["skor"]:
            return f"skor değişti ({em['skor']} -> {sk}), oynanmadı", None, None
        try:
            r = secenek_bul(em["eid"], em["sec"])
        except Exception as ex:
            r = None; log("bülten hatası:", ex)
        if not r:
            return "pazar/seçenek bültende yok", None, None
        if r[0] == "SOV":                               # REST'te çizgi henüz eski — yetişene kadar 3 sn arayla bekle
            sebep = f"iddaa çizgisi REST'te henüz {r[1]} (bekleniyor)"
            if time.time() - bas + 3 > SOV_BEKLE:
                return f"çizgi {em['sec'].split()[1]} iddaa'da {SOV_BEKLE} sn'de açılmadı (REST {r[1]})", None, None
            log(f"{key}: {sebep}")
            time.sleep(3)
            continue
        mid, ono, odd, ms, mn, cn = r
        if ms != 1 or not odd:
            sebep = f"pazar kapalı (s={ms})"
        elif float(odd) < MIN_ORAN:
            return f"oran {odd} < {MIN_ORAN}", odd, ono
        else:
            KOA.SON_HATA = getattr(KOA, "SON_HATA", [None]); KOA.SON_HATA[0] = None
            if em["sec"].split()[0] in ("Üst", "Alt"):      # 01.12 GÜVENLİK: gönderilecek pazarın çizgisi tam olarak istenen çizgi mi (son kez)
                r2 = secenek_bul(em["eid"], em["sec"])
                if not r2 or r2[0] == "SOV" or r2[0] != mid or r2[1] != ono:
                    sebep = "son kontrolde çizgi tutmadı"
                    if time.time() - bas + 3 > SOV_BEKLE:
                        return f"çizgi doğrulanamadı, oynanmadı", None, None
                    time.sleep(3); continue
            if KOA.kupon_oyna(em["eid"], mid, ono, None, mn, cn):   # 01.12: oran kontrolü bizde (≥1.20, skor+çizgi aynı) — modülün "oran düştü" reddi kapalı
                return "GÖNDERİLDİ", odd, ono
            sebep = f"iddaa reddetti ({KOA.SON_HATA[0] or '?'})"
        if time.time() - bas + TEKRAR_SN > TEKRAR_SURE:
            return sebep, odd, ono
        log(f"{key}: {sebep} — {TEKRAR_SN} sn sonra tekrar")
        time.sleep(TEKRAR_SN)
    return "deneme sınırı doldu, oynanmadı", None, None


def isle(em):
    try:
        durum, odd, ono = oyna(em)
    except Exception as ex:
        durum, odd, ono = f"hata {type(ex).__name__}: {ex}", None, None
    log(f"  -> {em['mac']} {em['sec']}: {durum} @{odd}")
    yaz(dict(em, durum=durum, gonderilen=odd, tutar=TUTAR, at=time.time()))
    if durum == "GÖNDERİLDİ":
        takip(em, time.time(), ono, odd)


def main():
    log("bingo_gercek basladi · GERÇEK KUPON · tutar", TUTAR, "₺ · klasör", os.getcwd())
    st = json.load(open(DURUM)) if os.path.exists(DURUM) else {}
    ofs = st.get("ofs", os.path.getsize(EMIR) if os.path.exists(EMIR) else 0)    # ilk açılışta eski emirler oynanmaz
    oynanan = set(st.get("oynanan", []))
    while True:
        if os.path.exists(EMIR) and os.path.getsize(EMIR) > ofs:
            with open(EMIR) as f:
                f.seek(ofs)
                satirlar = f.readlines()
                ofs = f.tell()
            for s in satirlar:
                try:
                    em = json.loads(s)
                except Exception:
                    continue
                key = f"{em['eid']}|{em['sec']}"
                if key in oynanan:
                    continue
                yas = time.time() - em["t"]
                if yas > MAX_YAS:
                    yaz(dict(em, durum=f"eski emir ({yas:.0f} sn)", at=time.time())); continue
                oynanan.add(key)
                if em.get("idd_once") and em.get("oran") and em["idd_once"] > em["oran"] * (1 + IDD_DUSMUS):
                    yaz(dict(em, durum=f"iddaa zaten düşürmüş ({em['idd_once']} -> {em['oran']}), oynanmadı", at=time.time()))
                    log(f"ATLA (iddaa önce düşürmüş) {em['mac']} {em['sec']} {em['idd_once']} -> {em['oran']}"); continue
                if em.get("gecikme") is not None and em["gecikme"] > MAX_GECIKME:
                    yaz(dict(em, durum=f"geç sinyal ({em['gecikme']:.0f} sn), oynanmadı", at=time.time()))
                    log(f"ATLA (geç sinyal {em['gecikme']:.0f} sn) {em['mac']} {em['sec']}"); continue
                log(f"EMİR {em['mac']} | {em['dk']}' {em['skor']} | {em['sec']} @{em['oran']} ({em['tur']}, sinyal {em['sinyal']})")
                threading.Thread(target=isle, args=(em,), daemon=True).start()   # 01.12: her emir ayrı iş parçacığında — biri tekrar denerken diğeri beklemez
            json.dump({"ofs": ofs, "oynanan": sorted(oynanan)[-2000:]}, open(DURUM, "w"))
        time.sleep(1)


def dogrula():
    """eski kayıtlar: son durumu 'GÖNDERİLDİ' olan emirleri Kuponlarım'dan kontrol et, OLUŞTU / RED yaz (python3 bingo_gercek.py dogrula).
    Maç bitmiş olabileceği için seçenek no'su yerine maç (eid) + kupon oranı (tek maçlık kupon: toplam oran = seçenek oranı) eşleştirilir."""
    son = {}
    for x in open(SONUC).read().splitlines():
        try:
            g = json.loads(x); son[(g["eid"], g["sec"])] = g
        except Exception:
            pass
    L = kuponlarim()
    for (eid, sec), g in son.items():
        if not str(g.get("durum", "")).startswith("GÖNDERİLDİ"):
            continue
        o = float(g.get("gonderilen") or g["oran"])
        bul = None
        for b in L:
            if (b.get("crdl") or 0) / 1000 < g["t"] - 10 or abs(float(b.get("to") or 0) - o) > 0.02:
                continue
            if any((m.get("ld") or {}).get("eid") == int(eid) for m in b.get("mc") or []):
                bul = b
        if bul:
            yaz(dict(g, durum="OLUŞTU", gonderilen=bul.get("to") or o, bsid=bul.get("bsid"), at=time.time()))
            print("OLUŞTU", g["mac"], sec, bul.get("to"))
        else:
            yaz(dict(g, durum="RED (iddaa kupon oluşturmadı)", at=time.time()))
            print("RED", g["mac"], sec, "@", o)


if __name__ == "__main__":
    dogrula() if sys.argv[1:] == ["dogrula"] else main()
