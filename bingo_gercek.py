"""Bingo 75+ Pinnacle KESKİN düşüş -> GERÇEK iddaa kuponu (01.12.2026 kullanıcı: 50 ₺, durma limiti yok, durdur deyince durur).
bingo.py keskin sinyalde data/bingo/emir.jsonl'e emir yazar (keskin05 = mevcut skor Üst +0.5, keskin = düşen seçeneğin kendisi).
Bu servis emirleri okur, iddaa canlı bülteninden pazarı/seçeneği bulur, güncel oranı kontrol eder ve kupon_oyna_api ile oynar.
Çalışma klasörü /root/iddaa-bot olmalı (kupon_oyna_api.py ve iddaa_oturum.json orada).
Kurallar: emir en fazla 30 sn eski · pazar açık (s=1) · güncel oran ≥ 1.20 · aynı maç+seçenek bir kez · pazar kapalı/kilitliyse 6 sn arayla 30 sn'ye kadar tekrar.
Sonuçlar data/bingo/gercek.jsonl (sayfa buradan okur)."""
import json, os, sys, time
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
TUTAR, MIN_ORAN, MAX_YAS, TEKRAR_SN, TEKRAR_SURE = 50, 1.20, 30, 6, 30     # 01.12: kapalı pazarda tekrar 60 -> 30 sn
KOA.TUTAR = TUTAR


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def yaz(d):
    with open(SONUC, "a") as f:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")


def secenek_bul(eid, sec):
    """canlı bültende (eid) seçeneği bul: (mid, ono, oran, pazar_durum, mn, cn)"""
    E = requests.get(KOA.BULTEN_CANLI, headers=KOA.H, timeout=15).json()["data"]["events"]
    for e in E:
        if e.get("i") != int(eid):
            continue
        a, b = sec.split(" ", 1)
        for m in e.get("m", []):
            st = m.get("st")
            if a == "MS" and st == 4:
                ad = {"1": ("1",), "X": ("X", "0"), "2": ("2",)}[b]
                mn = "Maç Sonucu"
            elif a in ("Üst", "Alt") and st == 14 and m.get("sov") is not None and abs(float(m["sov"]) - float(b)) < 1e-9:
                ad = (a,)
                mn = sec
            else:
                continue
            for o in m.get("o", []):
                if str(o.get("n")) in ad:
                    return m["i"], o.get("no"), o.get("odd"), m.get("s"), mn, e.get("cn") or ""
        return None
    return None


def oyna(em):
    key = f"{em['eid']}|{em['sec']}"
    bas = time.time()
    while True:
        try:
            r = secenek_bul(em["eid"], em["sec"])
        except Exception as ex:
            r = None; log("bülten hatası:", ex)
        if not r:
            return "pazar/seçenek bültende yok", None
        mid, ono, odd, ms, mn, cn = r
        if ms != 1 or not odd:
            sebep = f"pazar kapalı (s={ms})"
        elif float(odd) < MIN_ORAN:
            return f"oran {odd} < {MIN_ORAN}", odd
        else:
            KOA.SON_HATA = getattr(KOA, "SON_HATA", [None]); KOA.SON_HATA[0] = None
            if KOA.kupon_oyna(em["eid"], mid, ono, odd, mn, cn):
                return "GÖNDERİLDİ", odd
            sebep = f"iddaa reddetti ({KOA.SON_HATA[0] or '?'})"
        if time.time() - bas + TEKRAR_SN > TEKRAR_SURE:
            return sebep, odd
        log(f"{key}: {sebep} — {TEKRAR_SN} sn sonra tekrar")
        time.sleep(TEKRAR_SN)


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
                log(f"EMİR {em['mac']} | {em['dk']}' {em['skor']} | {em['sec']} @{em['oran']} ({em['tur']}, sinyal {em['sinyal']})")
                durum, odd = oyna(em)
                log(f"  -> {durum} @{odd}")
                yaz(dict(em, durum=durum, gonderilen=odd, tutar=TUTAR, at=time.time()))
            json.dump({"ofs": ofs, "oynanan": sorted(oynanan)[-2000:]}, open(DURUM, "w"))
        time.sleep(1)


if __name__ == "__main__":
    main()
