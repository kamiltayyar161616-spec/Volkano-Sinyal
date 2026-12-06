"""06.12 kullanıcı: Pinnacle canlıya geçerken oranları düşürüyor mu? (iddaa'daki açılış düşüşünün Pinnacle karşılığı)
Veri: PC'deki pin_topla.py -> /pin_al -> data/pin_full/{onu,canli}.json (pin_ani.oku ile okunur). Bahis yok, sadece kayıt + rapor.
  Maç öncesi : başlamaya ≤ 20 dk kalan maçların her okumada son oranları (son kayıt = başlamadan önceki son bülten)
  Canlı ilk  : aynı maç (parentId) canlı bültende ilk göründüğü an, dakika ≤ 3 ve skor 0-0 iken (bir kez)
  Anahtar    : (devre, tip, yan, seçim, çizgi) — moneyline 1/X/2, spread (handikap), total (alt/üst), team_total
  python3 pin_gecis.py calis | rapor"""
import json, os, sqlite3, sys, time
from datetime import datetime, timedelta, timezone
from statistics import mean, median

KOK = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, KOK)
import pin_ani as P

DB = os.path.join(KOK, "data", "pin_gecis.db")
TR = timezone(timedelta(hours=3))
ONCE_DK, DK_MAX = 20, 3


def log(*a):
    print(datetime.now(TR).strftime("%d.%m %H:%M:%S"), *a, flush=True)


def db():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS m (pid INTEGER PRIMARY KEY, mac TEXT, lig TEXT, bas INTEGER,
                 on_t INTEGER, on_o TEXT, cn_t INTEGER, cn_dk REAL, cn_o TEXT, durum TEXT, h INTEGER, a INTEGER)""")
    return c


def _k(key):
    _, per, tip, yan, des, L = key
    return f"{per}|{tip}|{yan}|{des}|{'' if L is None else f'{L:g}'}"


def onu_tur(c, son):
    f = os.path.join(P.KAYNAK, "onu.json")
    if not os.path.exists(f) or os.path.getmtime(f) == son.get("onu"):
        return 0
    son["onu"] = os.path.getmtime(f)
    try:
        alindi, M, O = P.oku("onu")
    except Exception as e:
        log("onu okunamadı", e); return 0
    now = time.time()
    n = 0
    for mid, b in M.items():
        if not b.get("bas") or not (now < b["bas"] <= now + ONCE_DK * 60):
            continue
        oj = {_k(k): v for k, v in O.items() if k[0] == mid}
        if not oj:
            continue
        c.execute("""INSERT INTO m (pid, mac, lig, bas, on_t, on_o, durum) VALUES (?,?,?,?,?,?,'once')
                     ON CONFLICT(pid) DO UPDATE SET on_t=excluded.on_t, on_o=excluded.on_o WHERE cn_t IS NULL""",
                  (b["pid"], b["mac"], b["lig"], int(b["bas"]), int(alindi), json.dumps(oj)))
        n += 1
    c.commit()
    return n


def canli_tur(c, son):
    f = os.path.join(P.KAYNAK, "canli.json")
    if not os.path.exists(f) or os.path.getmtime(f) == son.get("canli"):
        return 0
    son["canli"] = os.path.getmtime(f)
    bekle = {r[0]: r[1] for r in c.execute("SELECT pid, bas FROM m WHERE cn_t IS NULL AND durum='once'")}
    if not bekle:
        return 0
    try:
        alindi, M, O = P.oku("canli")
    except Exception as e:
        log("canli okunamadı", e); return 0
    n = 0
    for mid, b in M.items():
        if b["pid"] not in bekle:
            continue
        sk = b.get("skor") or (0, 0)
        dk = b.get("dk")
        if dk is None:
            dk = max(0.0, (alindi - bekle[b["pid"]]) / 60)
        if sk[0] or sk[1] or dk > DK_MAX:
            c.execute("UPDATE m SET durum=? WHERE pid=?", (f"atlandı ({dk:.0f}' {sk[0]}-{sk[1]})", b["pid"]))
            continue
        oj = {_k(k): v for k, v in O.items() if k[0] == mid}
        if not any(k.startswith("0|moneyline") for k in oj):
            continue
        c.execute("UPDATE m SET cn_t=?, cn_dk=?, cn_o=?, durum='canli' WHERE pid=?", (int(alindi), dk, json.dumps(oj), b["pid"]))
        n += 1
    c.execute("UPDATE m SET durum='canlı yok' WHERE cn_t IS NULL AND durum='once' AND bas < ?", (int(time.time()) - 900,))
    c.commit()
    return n


def sonuc_tur(c):
    try:
        from iddaa_ani import goaloo_sonuc
    except Exception:
        return
    for pid, mac, bas in c.execute("SELECT pid, mac, bas FROM m WHERE cn_t IS NOT NULL AND h IS NULL AND bas < ?",
                                   (int(time.time()) - 2 * 3600,)).fetchall():
        try:
            r = goaloo_sonuc(mac, bas)
        except Exception:
            r = None
        if r and r[0] is not None:
            c.execute("UPDATE m SET h=?, a=? WHERE pid=?", (r[0], r[1], pid))
    c.commit()


def calis():
    c = db()
    log("PİNNACLE GEÇİŞ kaydı başladı · maç öncesi son -> canlı ilk (dk ≤ 3, 0-0) · veri: PC pin_topla")
    son, s_son = {}, 0
    while True:
        try:
            a = onu_tur(c, son)
            b = canli_tur(c, son)
            if a or b:
                log(f"maç öncesi {a} maç · canlı ilk {b} maç")
            if time.time() - s_son > 900:
                sonuc_tur(c); s_son = time.time()
        except Exception as ex:
            log("HATA", type(ex).__name__, str(ex)[:200]); time.sleep(10)
        time.sleep(10)


# ---------------------------------------------------------------- rapor
def _ana(O, tip, per=0):
    """bir maçta tip için ana çizgi: iki tarafın oranları birbirine en yakın çizgi"""
    G = {}
    for k, v in O.items():
        p, t, yan, des, L = k.split("|")
        if int(p) != per or t != tip:
            continue
        G.setdefault(L, {})[des] = v
    G = {L: s for L, s in G.items() if len(s) >= 2}
    if not G:
        return None, None
    L = min(G, key=lambda L: abs(list(G[L].values())[0] - list(G[L].values())[1]) if len(G[L]) == 2 else 9)
    return L, G[L]


def rapor():
    c = db()
    print("durum:", dict(c.execute("SELECT durum, COUNT(*) FROM m GROUP BY durum").fetchall()))
    R = c.execute("SELECT mac, on_o, cn_o, on_t, cn_t, cn_dk, bas FROM m WHERE cn_o IS NOT NULL").fetchall()
    if not R:
        print("henüz canlıya geçiş kaydı yok"); return
    print(f"{len(R)} maç · maç öncesi son bülten ile canlı ilk okuma arası medyan {median((r[4] - r[3]) / 60 for r in R):.1f} dk"
          f" · canlı ilk dakika medyan {median(r[5] for r in R):.1f}")
    for tip, ad in (("moneyline", "MAÇ SONUCU 1/X/2"), ("total", "ALT/ÜST (ana çizgi)"), ("spread", "HANDİKAP (ana çizgi)")):
        mj0, mj1, deg, fav, ikisi, kay, n = [], [], {}, [], 0, 0, 0
        for mac, oo, co, *_ in R:
            O, C = json.loads(oo), json.loads(co)
            if tip == "moneyline":
                a = {k.split("|")[3]: v for k, v in O.items() if k.startswith("0|moneyline")}
                b = {k.split("|")[3]: v for k, v in C.items() if k.startswith("0|moneyline")}
                L0 = L1 = ""
            else:
                L0, a = _ana(O, tip)
                L1, _ = _ana(C, tip)
                if L0 is None:
                    continue
                b = {k.split("|")[3]: v for k, v in C.items() if k.startswith(f"0|{tip}|") and k.split("|")[4] == L0}
                if L1 != L0:
                    kay += 1
            if not a or set(a) != set(b) or len(a) < 2:
                continue
            n += 1
            mj0.append(sum(1 / v for v in a.values()) - 1); mj1.append(sum(1 / v for v in b.values()) - 1)
            for s in a:
                deg.setdefault(s, []).append((b[s] - a[s]) / a[s])
            f = min(a, key=a.get)
            fav.append((b[f] - a[f]) / a[f])
            ikisi += all(b[s] < a[s] - 0.005 for s in a)
        if not n:
            continue
        print(f"\n== {ad}: {n} maç" + (f" · ana çizgisi kayan {kay}" if tip != "moneyline" else ""))
        print(f"   marj: maç öncesi %{100 * mean(mj0):.2f} -> canlı ilk %{100 * mean(mj1):.2f} (fark {100 * (mean(mj1) - mean(mj0)):+.2f} puan)")
        for s, d in sorted(deg.items()):
            print(f"   {P.SEC.get(s, s):<4} ort değişim %{100 * mean(d):+.2f} · düşen %{round(100 * sum(1 for x in d if x < -0.005) / len(d))}"
                  f" · yükselen %{round(100 * sum(1 for x in d if x > 0.005) / len(d))}")
        print(f"   maç öncesi FAVORİ: ort değişim %{100 * mean(fav):+.2f} · bütün seçenekleri BİRDEN düşen maç %{round(100 * ikisi / n)}")


if __name__ == "__main__":
    {"calis": calis, "rapor": rapor}.get(sys.argv[1] if len(sys.argv) > 1 else "rapor", rapor)()
