"""09.12 kullanıcı: "3+ kusursuz olmalı" — 3+ (ve karşılaştırma için 2'li) Üst sinyallerinin HER BİRİ, özellikleri ve sonucu. SADECE OKUR.
Kaybeden (+2 gol gelmedi / +1 gol gelmedi) sinyallerin ortak özelliğini bulmak için: dakika, skor, en düşük/yüksek değer, Pinnacle'ın
en alt çizgi ihtimali, iddaa son 2 dk düşüşü, son golden bu yana geçen süre, kırmızı kart, lig tipi (U19/U21/kadın).
Kullanım: python3 ucuz3_kayip.py [gün=30] [en_az=3]"""
import os
import re
import sqlite3
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import iddaa_skor
import iddaa_ani as IA

# 09.12 kullanıcı: "takım eşleştirmeleri doğru olsun" — analiz için SIKI Goaloo eşleştirme (bot'un kendi eşleştirmesine dokunulmaz):
#  - iki takımda da GENEL OLMAYAN en az bir ortak kelime (Rovers / Town / Real / Sporting gibi kelimeler tek başına yetmez)
#  - altyapı/kadın/rezerv işareti aynı, başlama ±90 dk, tek aday (iki aday çıkarsa sonuç YOK — yanlış eşleşmektense boş)
GENEL = {"real", "sporting", "atletico", "athletic", "inter", "dinamo", "dynamo", "racing", "union", "deportivo", "olympic", "olimpia",
         "rovers", "town", "wanderers", "county", "albion", "rangers", "athletico", "sport", "clube", "saint", "st", "san", "santa",
         "sv", "fk", "tsv", "vfb", "vfl", "spvgg", "us", "as", "ss", "ca", "cs", "csd", "ad", "sd", "ud", "cd", "fc", "sc", "ac", "nk",
         "hapoel", "maccabi", "beitar", "fortuna", "borussia", "eintracht", "hertha", "stade", "olympique", "estudiantes", "independiente",
         "universidad", "nacional", "central", "juventud", "academia", "akademi", "spor", "club", "city", "united", "fc", "1", "2"}
_GLH = {"L": None}


def EK(ad):
    """09.12 kullanıcı: U21 / U19 / kadın / rezerv A takımıyla ve birbiriyle KARIŞMASIN — iddaa ve Goaloo yazımları tek biçime"""
    x = str(ad)
    x = re.sub(r"(?i)\bu[\s\-_]?(\d{2})\b", r" u\1 ", x)                    # U-19, U 19, U_19 -> u19
    x = re.sub(r"(?i)\((k|w|f|bayan|kad[ıi]n)\)|\b(kad[ıi]n|bayan|ladies|femin\w*|women|frauen|dames)\b", " women ", x)
    x = re.sub(r"(?i)\b(yth|youth|gen[çc]ler|gen[çc]|jun\w*|juvenil\w*|primavera)\b", " youth ", x)
    x = re.sub(r"(?i)\b(res|reserves?|rezerv|amat\w*|am)\b\.?|^\s*jong\b", " res ", x)   # Jong Ajax = Ajax rezerv
    x = re.sub(r"(?i)\b(ii|b)\s*$", " res ", x.strip())                       # sondaki II / B = ikinci takım
    k = IA._ek(x)
    return {"res" if z in ("ii", "b") else z for z in k}


def goaloo_ham():
    if _GLH["L"] is None:
        _GLH["L"] = []
        for url in IA._GURL:
            try:
                t = IA.SI.get(url, headers={"Referer": url.rsplit("/gf/", 1)[0] + "/"}, timeout=20).text
            except Exception:
                continue
            for no, ev, dep, bas, yari, durum, h, a, ih, ia in IA.GL_RE.findall(t):
                try:
                    bt = datetime.strptime(bas, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
                except Exception:
                    continue
                _GLH["L"].append(dict(ev=ev, dep=dep, e=IA._norm(ev), d=IA._norm(dep), bt=bt, du=int(durum), h=int(h), a=int(a),
                                      ek=EK(ev) | EK(dep)))
            if len(_GLH["L"]) > 20:
                break
    return _GLH["L"]


def U_goaloo(mac, t, dk):
    """-> ((h, a) ya da None, açıklama)"""
    try:
        ev, dep = mac.split(" - ", 1)
    except ValueError:
        return None, "ad bölünemedi"
    e, d, ek = IA._norm(ev), IA._norm(dep), EK(ev) | EK(dep)
    bas = t - 60 * ((dk or 0) + (15 if (dk or 0) > 45 else 0))
    aday = [g for g in goaloo_ham() if g["ek"] == ek and abs(g["bt"] - bas) <= 90 * 60
            and (e & g["e"]) - GENEL and (d & g["d"]) - GENEL]
    if not aday:
        return None, "Goaloo'da bulunamadı"
    if len(aday) > 1:
        return None, "BELİRSİZ: " + " | ".join(f"{g['ev']} - {g['dep']}" for g in aday[:3])
    g = aday[0]
    ac = f"Goaloo: {g['ev']} - {g['dep']} (başlama farkı {abs(g['bt'] - bas) / 60:.0f} dk)"
    if g["du"] != -1:
        return None, ac + " · BİTMEDİ"
    return (g["h"], g["a"]), ac

GUN = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 30
EN_AZ = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 3
HEPSI = "hepsi" in sys.argv[1:]
TR = timezone(timedelta(hours=3))
u = sqlite3.connect(f"file:{os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'ucuz_bot.db')}?mode=ro", uri=True, timeout=30)
sinir = int(time.time()) - GUN * 86400
SK = defaultdict(list)
for iid, t, g1, g2 in u.execute("SELECT iid, t, g1, g2 FROM skor ORDER BY t"):
    SK[iid].append((t, g1, g2))
G = defaultdict(lambda: defaultdict(list))
KAY = {}                                                  # iz'e kaydedilmiş sonuç (iddaa / Goaloo / 7M) — resmi sonuç yoksa
for t, iid, mac, lig, dk, g1, g2, cz, o, adil, r, kirm, dus, h, a in u.execute(
        "SELECT t, iid, mac, lig, dk, g1, g2, cz, oran, adil, r, kirmizi, idd_dus, h, a FROM iz WHERE t > ? AND sinyal LIKE 'Üst%' ORDER BY t", (sinir,)):
    G[(iid, g1, g2)][t // 60].append(dict(t=t, mac=mac, lig=lig or "", dk=dk, cz=cz, o=o, adil=adil, r=r, kirm=kirm, dus=dus))
    if h is not None:
        KAY[iid] = (h, a)


def ilk_gol(iid, t, g):
    L = SK.get(iid) or []
    for i, (tt, a1, a2) in enumerate(L):
        if tt <= t or a1 + a2 <= g:
            continue
        if any(x[1] + x[2] < a1 + a2 for x in L[i + 1:] if x[0] - tt <= 120):
            continue                                     # iptal edilen gol
        return tt - t
    return None


def son_gol(iid, t, g):
    """sinyalden önceki son gol kaç sn önce (skor bu değere ilk ne zaman geldi)"""
    L = [x for x in (SK.get(iid) or []) if x[0] <= t]
    for tt, a1, a2 in L:
        if a1 + a2 == g:
            return t - tt
    return None


S, ATLA = [], []
for (iid, g1, g2), D in G.items():
    # 09.12: canlı kart aynı taramada ucuz olan çizgileri sayar; iz'e her çizgi ilk ucuzladığında yazılır -> 5 dk penceresinde say
    R_ = sorted((x for v in D.values() for x in v), key=lambda x: x["t"])
    en = None
    for i, x in enumerate(R_):
        pen = [y for y in R_[i:] if y["t"] - x["t"] <= 300]
        k = len({y["cz"] for y in pen})
        if en is None or k > en[0]:
            en = (k, pen)
    an = en[1]
    czs = sorted({x["cz"] for x in an})
    if len(czs) < EN_AZ:
        continue
    x0 = min(an, key=lambda x: x["cz"])
    if x0["dk"] >= 75:
        continue
    # 09.12 kullanıcı: sonuç Goaloo'dan (bitmiş maç; Goaloo listesi sadece son 1-2 günü tutar) -> iddaa resmi -> botun o gün
    # kaydettiği sonuç (iddaa / Goaloo / 7M). Hiçbiri yoksa sinyal ATLANIR (canlı skor tablosu maç bitince sıfırlanabiliyor, kullanılmaz)
    r, esl = U_goaloo(x0["mac"], an[0]["t"], x0["dk"])
    kaynak = "Goaloo"
    if not r:
        try:
            r = iddaa_skor.sonuc(iid)
        except Exception:
            r = None
        r, kaynak = ((r[0], r[1]) if r and r[0] is not None else None), "iddaa"
    if not r and KAY.get(iid):
        r, kaynak = KAY[iid], "bot kaydı"
    g = g1 + g2
    if r and (r[0] < g1 or r[1] < g2):                  # sonuç sinyal anındaki skordan az olamaz -> kaynak hatalı, kullanma
        ATLA.append((x0["mac"], f"{kaynak} sonucu {r[0]}-{r[1]} < sinyal skoru {g1}-{g2}")); r = None
    if not r:
        ATLA.append((x0["mac"], esl)); continue
    ek = r[0] + r[1] - g
    rs = [x["r"] for x in an]
    lig = x0["lig"].lower() + " " + x0["mac"].lower()
    S.append(dict(esl=esl, kaynak=kaynak, n=len(czs), t=an[0]["t"], mac=x0["mac"], lig=x0["lig"], dk=x0["dk"], skor=f"{g1}-{g2}", g=g, son=f"{r[0]}-{r[1]}", ek=ek,
                  dmin=min(rs), dmax=max(rs), alt=czs[0], alt_fark=czs[0] - g, p_alt=round(1 / x0["adil"], 2) if x0["adil"] else None,
                  dus=max((x["dus"] or 0) for x in an), kirm=any(x["kirm"] for x in an), ilk=ilk_gol(iid, an[0]["t"], g),
                  songol=son_gol(iid, an[0]["t"], g),
                  genc=bool(re.search(r"u1\d|u2\d|youth|reserve|\(k\)|women|kadın|\(w\)", lig))))
S.sort(key=lambda s: s["t"])

def bol(ad, f):
    D = defaultdict(list)
    for s in S:
        k = f(s)
        if k is not None:
            D[k].append(s)
    print(f"\n{ad}:")
    for k in sorted(D, key=str):
        L = D[k]; n = len(L)
        print(f"  {str(k):22} n={n:3d} · golsüz %{100 * sum(s['ek'] <= 0 for s in L) / n:3.0f} · +1 %{100 * sum(s['ek'] >= 1 for s in L) / n:3.0f}"
              f" · +2 %{100 * sum(s['ek'] >= 2 for s in L) / n:3.0f} · +3 %{100 * sum(s['ek'] >= 3 for s in L) / n:3.0f}")


print(f"=== {GUN} gün · 3+ Üst sinyali · {len(S)} sinyal (sonuçlu) · tutma oranları ===")
bol("aynı anda kaç sinyal", lambda s: s["n"])
bol("dakika", lambda s: "0-20'" if s["dk"] < 20 else "20-35'" if s["dk"] < 35 else "35-50'" if s["dk"] < 50 else "50-74'")
bol("en düşük değer (dmin)", lambda s: "<0.15" if s["dmin"] < 0.15 else "0.15-0.20" if s["dmin"] < 0.20 else "0.20-0.25" if s["dmin"] < 0.25 else "≥0.25")
bol("en yüksek değer (dmax)", lambda s: "<0.40" if s["dmax"] < 0.40 else "0.40-0.45" if s["dmax"] < 0.45 else "≥0.45")
bol("en alt çizgi skordan uzaklık", lambda s: f"+{s['alt_fark']:g}")
bol("Pinnacle en alt çizgi ihtimali", lambda s: None if s["p_alt"] is None else "<0.20" if s["p_alt"] < 0.20 else "0.20-0.30" if s["p_alt"] < 0.30 else "0.30-0.45" if s["p_alt"] < 0.45 else "≥0.45")
bol("iddaa son 2 dk düşüşü", lambda s: "düşüş ≥%5" if (s["dus"] or 0) >= 0.05 else "düşüş yok")
bol("son golden bu yana", lambda s: None if s["songol"] is None else "<2 dk (gol yeni)" if s["songol"] < 120 else "2-10 dk" if s["songol"] < 600 else "10+ dk")
bol("skor", lambda s: "0-0" if s["g"] == 0 else "1 gol" if s["g"] == 1 else "2 gol" if s["g"] == 2 else "3+ gol")
bol("genç/kadın/rezerv", lambda s: "evet" if s["genc"] else "hayır")
bol("kırmızı kart", lambda s: "var" if s["kirm"] else "yok")
bol("SON GOL × EN DÜŞÜK DEĞER", lambda s: None if s["songol"] is None else
    ("gol yeni <2dk" if s["songol"] < 120 else "gol eski ≥2dk") + " · " + ("dmin 0.15-0.20" if 0.15 <= s["dmin"] < 0.20 else "dmin diğer"))

print(f"\n=== {GUN} gün · {'3+' if EN_AZ >= 3 else '2+'} Üst sinyali (75'+ hariç) · {len(S)} maç · sonuç: Goaloo › iddaa resmi › bot kaydı ===")
print(f"\n--- {'BÜTÜN SİNYALLER' if HEPSI else 'KAYBEDENLER (+2 gol gelmedi)'} ---")
print("tarih saat  dk skor  n dmin dmax altÇz p_alt düşüş songol  genç kırm | son   ek  +1 +2 ilkgol | maç")
for s in (S if HEPSI else [x for x in S if x['ek'] < 2]):
    print(f"{datetime.fromtimestamp(s['t'], TR):%d.%m %H:%M} {s['dk']:3.0f} {s['skor']:4} {s['n']} {s['dmin']:.2f} {s['dmax']:.2f} "
          f"{s['alt']:4g} {s['p_alt'] or 0:5.2f} {s['dus'] or 0:5.2f} {(str(s['songol'] // 60) + 'dk') if s['songol'] is not None else '-':>6} "
          f"{'E' if s['genc'] else '-':>4} {'🟥' if s['kirm'] else '-':>4} | {s['son']:5} {s['ek']:2d} {'✓' if s['ek'] >= 1 else '✗':>3} {'✓' if s['ek'] >= 2 else '✗':>2} "
          f"{(str(round(s['ilk'] / 60, 1)) + 'dk') if s['ilk'] is not None else 'yok':>6} | {s['mac'][:34]}"
          + f"  [{s['kaynak']}]")
    print(f"{'':16}↳ {s['esl']}")


print(f"\nsonucu bulunamayan / hatalı (listeye alınmadı): {len(ATLA)}")
for m, n in ATLA[-15:]:
    print(f"  {m[:40]:40} {n}")
