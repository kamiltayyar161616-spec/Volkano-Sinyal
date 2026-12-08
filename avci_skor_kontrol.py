"""PATRON (avci) sonuç kontrolü — 08.12 kullanıcı: Bayern U19 - Slavia U19 2-2 bitti, PATRON 0-1 TUTTU yazdı.
Kaydedilmiş her sonucu üç kaynakla karşılaştırır: NowGoal (ng_match), 7M goaldata (gol listesi HAM + en çok gollü skor), iddaa sonuç kaydı.
  python3 avci_skor_kontrol.py Bayern            # tek maç: bütün kaynakları HAM göster (sadece okur)
  python3 avci_skor_kontrol.py hepsi [gün=14]    # bütün sonuçlanmış kayıtlar: uyuşmayanları listele (sadece okur)
  python3 avci_skor_kontrol.py duzelt [gün=14]   # uyuşmayanları düzelt (sonuc + kupon durumu/getirisi)"""
import json
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone

import avci
import m7_arsiv as A
import nowgoal as ng


def ng_skor(mid):
    n = sqlite3.connect(f"file:{ng.DB_FILE}?mode=ro", uri=True, timeout=20)
    r = n.execute("SELECT status, ft_h, ft_a, ht_h, ht_a FROM ng_match WHERE mid=?", (mid,)).fetchone()
    n.close()
    return r


def m7_ham(mid, ev, dep, ko):
    import kelly_tab as K
    b = K.m7_bul(ev, dep, avci._dt(ko))
    if not b:
        return None, None
    st, body = A.get(f"https://data.7mdt.com/goaldata/en/{b[1]}.js")
    return b[1], (A.goller_oku(body) if st == 200 else None)


def en_cok(gl):
    gs = [g for _, g in (gl or []) if g and g[0].isdigit() and "-" in g]
    return max(gs, key=lambda s: sum(int(x) for x in s.split("-"))) if gs else None


def kayitlar(gun):
    c = avci.db()
    R = []
    for ts, tb in (("sinyal", "bahis"), ("vk_sinyal", "vk_bahis")):
        for mid, taraf, ev, dep, ko, sonuc in c.execute(
                f"SELECT mid, taraf, ev, dep, ko, sonuc FROM {ts} WHERE sonuc LIKE '%|%' AND ko > ?",
                ((datetime.now(timezone.utc) - timedelta(days=gun)).isoformat(),)).fetchall():
            R.append((ts, tb, mid, taraf, ev, dep, ko, sonuc))
    c.close()
    return R


def tek(q):
    for ts, tb, mid, taraf, ev, dep, ko, sonuc in kayitlar(30):
        if q.lower() not in f"{ev} {dep}".lower():
            continue
        print(f"\n# {ts} · {ev} - {dep} · ko {ko} · {taraf} · KAYIT: {sonuc}")
        print("  NowGoal :", ng_skor(mid))
        i, gl = m7_ham(mid, ev, dep, ko)
        print("  7M id   :", i, "· gol listesi (ham, sırasıyla):", gl, "· son eleman:", (gl or [[None, None]])[-1][1], "· en çok gollü:", en_cok(gl))
        try:
            print("  iddaa   :", avci._sonuc_iddaa(ev, dep, ko))
        except Exception as e:
            print("  iddaa   : hata", e)


def hepsi(gun, duzelt=False):
    c = avci.db() if duzelt else None
    yanlis = 0
    for ts, tb, mid, taraf, ev, dep, ko, sonuc in kayitlar(gun):
        kay = sonuc.split("|")[0]
        r = ng_skor(mid)
        dogru, kaynak = None, None
        if r and r[0] == "finished" and r[1] is not None:
            dogru, kaynak = f"{r[1]}-{r[2]}", "NowGoal"
        else:
            try:
                s = avci._sonuc_iddaa(ev, dep, ko)
            except Exception:
                s = None
            if s:
                dogru, kaynak = f"{s[0]}-{s[1]}", "iddaa"
            else:
                _, gl = m7_ham(mid, ev, dep, ko)
                time.sleep(0.4)
                e = en_cok(gl)
                if e:
                    dogru, kaynak = e, "7M(en çok gol)"
        if not dogru or dogru == kay:
            continue
        h, a = map(int, dogru.split("-"))
        k = avci.kazandi(taraf, h, a)
        yanlis += 1
        print(f"❌ {ts:9} {ev} - {dep} · {taraf} · kayıt {sonuc} → doğru {dogru} ({kaynak}) · {'tuttu' if k else 'yattı' if k is not None else '?'}")
        if duzelt and k is not None:
            c.execute(f"UPDATE {ts} SET sonuc=? WHERE mid=? AND taraf=?", (f"{dogru}|{'tuttu' if k else 'yattı'}", mid, taraf))
            if k:
                c.execute(f"UPDATE {tb} SET durum='kazandı', getiri=ROUND(tutar * oran, 2) WHERE mid=? AND taraf=? AND durum IN ('kazandı','kaybetti')", (mid, taraf))
            else:
                c.execute(f"UPDATE {tb} SET durum='kaybetti', getiri=0 WHERE mid=? AND taraf=? AND durum IN ('kazandı','kaybetti')", (mid, taraf))
    if c:
        c.commit(); c.close()
    print(f"\nuyuşmayan: {yanlis}" + (" · DÜZELTİLDİ" if duzelt else " · (düzeltmek için: duzelt)"))


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "hepsi"
    g = int(sys.argv[2]) if len(sys.argv) > 2 else 14
    hepsi(g, a == "duzelt") if a in ("hepsi", "duzelt") else tek(a)
