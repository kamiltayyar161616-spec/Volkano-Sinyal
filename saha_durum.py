"""SAHA durum raporu — SADECE OKUR. Uzlaşı, ARB, İddaa Sinyal sekmelerinin servis durumu, veri tazeliği, aktif sinyal ve karnesi.
Kullanım: python3 saha_durum.py"""
import subprocess


def svc(ad):
    try:
        return subprocess.run(["systemctl", "is-active", ad], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return "?"


def karne(K):
    for k in K or []:
        print(f"   · {k.get('ad', '?'):38} n={k.get('n'):4} tuttu %{k.get('yuz')} (beklenen %{k.get('bek')}) · ROI {k.get('roi')}%")


print("=" * 70 + "\n1) UZLAŞI  (servis xb-sapma:", svc("xb-sapma") + ")")
try:
    import xb_sapma
    d = xb_sapma.sayfa()
    print(f"   veri {d.get('yas')} sn önce · canlı maç {d.get('canli')} · kart {len(d.get('M') or [])} · oynanacak grup {len(d.get('G') or [])}"
          f" · sonuç bekleyen {d.get('bekleyen')} · biten {len(d.get('B') or [])}")
    karne(d.get("karne"))
except Exception as e:
    print("   HATA:", repr(e)[:200])

print("=" * 70 + "\n2) ARB  (servis arb-para:", svc("arb-para") + ")")
try:
    import arb_para
    d = arb_para.sayfa()
    print(f"   veri {d.get('yas')} sn önce · son 1 saat {len(d.get('C') or [])} · maç öncesi {len(d.get('O') or [])} · gruplu kart {len(d.get('GA') or [])}"
          f" · sonuç bekleyen {d.get('bekleyen')} · biten {len(d.get('B') or [])}")
    karne(d.get("karne"))
except Exception as e:
    print("   HATA:", repr(e)[:200])

print("=" * 70 + "\n3) İDDAA SİNYAL  (servis iddaa-sinyal:", svc("iddaa-sinyal") + ")")
try:
    import iddaa_sinyal
    d = iddaa_sinyal.sayfa()
    kr, kd = d.get("karne") or {}, d.get("karne_d") or {}
    print(f"   veri {d.get('veri_yas')} sn önce · takip edilen canlı maç {d.get('canli')} · çalışan kural {len(d.get('calisan') or [])}"
          f" · GÜÇLÜ aktif {len(d.get('aktif') or [])} · zayıf aktif {len(d.get('deneme') or [])}")
    for k in d.get("calisan") or []:
        print(f"   · kural {' · '.join(k['k']):28} tuttu %{k['tut']} · öğrenme ROI {k['ogr']['roi']}% · sınama ROI {k['sin']['roi']}%")
    print(f"   GÜÇLÜ karne: {kr.get('w', 0)}/{kr.get('n', 0)} · ROI {kr.get('roi')}% · golü 10 dk içinde %{kr.get('gol10')}")
    print(f"   zayıf karne: {kd.get('w', 0)}/{kd.get('n', 0)} · ROI {kd.get('roi')}%")
    for x in (d.get("biten") or [])[:8]:
        print(f"     {x.get('gun')} {x.get('saat')} {'GÜÇLÜ' if x.get('tip') == 'ana' else 'zayıf'} {str(x.get('mac'))[:30]:30} {int(x.get('dk') or 0)}' "
              f"{x.get('g1')}-{x.get('g2')} {x.get('takim')} gol → {'✅' if x.get('kaz') else '❌' if x.get('kaz') == 0 else '…'} {x.get('h')}-{x.get('a')}")
except Exception as e:
    print("   HATA:", repr(e)[:200])
