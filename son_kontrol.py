"""Son kontrol (SADECE OKUR): Pinnacle veri akışı, PİN ANİ sinyal/kupon sekmeleri, iddaa ANİ TERS, Avcı 1xBet + Volkano, servisler.
python3 son_kontrol.py"""
import json, os, sqlite3, subprocess, time

KOK = os.path.dirname(os.path.abspath(__file__))
D = lambda *p: os.path.join(KOK, "data", *p)
now = time.time()


def js(p):
    try:
        return json.load(open(p))
    except Exception as ex:
        return {"_hata": str(ex)}


def yas(p):
    try:
        return f"{int(now - os.path.getmtime(p))} sn önce"
    except Exception:
        return "YOK"


print("=== SERVİSLER")
for s in ("pin-ani", "iddaa-ani", "ucuz-bot", "vk-canli-avci"):
    r = subprocess.run(["systemctl", "is-active", s], capture_output=True, text=True).stdout.strip()
    print(f"  {s:14} {r}")

print("\n=== PINNACLE VERİ (PC toplayıcı)")
for t in ("canli", "onu"):
    print(f"  {t:6} dosyası son güncelleme: {yas(D('pin_full', t + '.json'))}")
P = js(D("pin_ani.json"))
print(f"  PİN ANİ özet dosyası: {yas(D('pin_ani.json'))}")

print("\n=== PİN ANİ SİNYALLER (Pinnacle oranıyla, iade hariç)")
for t, ad in (("canli", "CANLI"), ("onu", "MAÇ ÖNCESİ")):
    x = P.get(t) or {}
    top = next((r for r in x.get("tablo") or [] if r.get("ad") == "TOPLAM"), {})
    print(f"  {ad:11} sinyal {x.get('n')} · biten {x.get('biten')} · seçenek {top.get('n')} tuttu {top.get('tut')} "
          f"(%{top.get('gercek')} / ima %{top.get('beklenen')}) ROI %{top.get('roi')} · son okuma {(x.get('durum') or {}).get('mac')} maç")

print("\n=== PİN ANİ KUPONLAR (iddaa oranıyla)")
for k, ad in (("kupon", "CANLI KUPON"), ("kupon_onu", "MAÇ ÖNCESİ KUPON"), ("seckin", "SEÇKİN KUPON")):
    x = P.get(k) or {}
    if not x:
        print(f"  {ad:17} veri yok"); continue
    print(f"  {ad:17} kasa {x.get('kasa0'):.0f} → bakiye {x.get('bakiye')} · oynanan {x.get('oyn')} · biten {x.get('biten')} tuttu {x.get('tut')} "
          f"(ima %{x.get('ima')}) · net {x.get('net')} ROI %{x.get('roi')} · açıkta {x.get('acik')} · reddedilen {x.get('nred')}")
    for g in x.get("grup") or []:
        print(f"      {g['ad']:16} {g['n']} biten, {g['tut']} tuttu, net {g['net']}, ROI %{g['roi']}")
    for g in x.get("sd") or []:
        print(f"      {g['ad']:16} {g['n']} biten, {g['tut']} tuttu (ima %{g['ima']}), net {g['net']}, ROI %{g['roi']}")
try:
    c = sqlite3.connect(f"file:{D('pin_ani.db')}?mode=ro", uri=True)
    print(f"  bitmiş ama sonuçsuz sinyal (son 30 sa): "
          f"{c.execute('SELECT COUNT(*) FROM sinyal WHERE h IS NULL AND bas BETWEEN ? AND ?', (now - 30 * 3600, now - 3 * 3600)).fetchone()[0]}")
    print(f"  çift kayıt (aynı maç aynı an): {c.execute('SELECT COUNT(*) FROM sinyal s WHERE EXISTS (SELECT 1 FROM sinyal z WHERE z.tur=s.tur AND z.pid=s.pid AND z.t=s.t AND z.id<s.id)').fetchone()[0]}")
except Exception as ex:
    print("  pin_ani.db HATA", ex)

print("\n=== iddaa ANİ")
I = js(D("iddaa_ani.json"))
print(f"  özet dosyası: {yas(D('iddaa_ani.json'))}")
for t, ad in (("canli", "CANLI"), ("onu", "MAÇ ÖNCESİ")):
    x = I.get(t) or {}
    top = next((r for r in x.get("tablo") or [] if r.get("ad") == "TOPLAM"), {})
    tz = ((x.get("ters") or {}).get("toplam")) or {}
    ks = ((x.get("ters") or {}).get("kasa")) or {}
    print(f"  {ad:11} sinyal {x.get('n')} biten {x.get('biten')} · düşen seçenek tuttu %{top.get('gercek')} (ima %{top.get('beklenen')}) ROI %{top.get('roi')}")
    print(f"  {'':11} TERS kupon: {tz.get('biten')} biten, {tz.get('tut')} tuttu (ima %{tz.get('beklenen')}), net {tz.get('net')} ROI %{tz.get('roi')} · bakiye {ks.get('bakiye')}")

print("\n=== AVCI (PATRON)")
try:
    import avci
    c = sqlite3.connect(f"file:{avci.DB}?mode=ro", uri=True)
    k = avci.kasa(c); v = avci.vk_kasa(c)
    print(f"  1xBet  : {k}")
    print(f"  Volkano: {v}")
    print(f"  son sinyal: {c.execute('SELECT MAX(at) FROM sinyal').fetchone()[0]} · son Pinnacle okuma: {c.execute('SELECT MAX(at) FROM snap').fetchone()[0]}")
except Exception as ex:
    print("  avci HATA", type(ex).__name__, ex)
