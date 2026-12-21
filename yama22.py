"""YAMA22 (21.12 kullanıcı): 'BİR GOL DAHA' oran kaydı — bahis YOK, sadece kayıt.
Bot bir bahsi oynadığında maçı izler (ucuz_bot.db skor, 5 sn'de bir, en fazla 90 dk). 1. gol gelince Volkano'nun yeni skor+0.5 Üst
oranını 0/30/60/120/180. sn'lerde okur -> /root/volkano-bot/gol2_kayit.jsonl. Analiz: gol2_analiz.py (2. gol geldi mi, gereken oranla kıyas)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA22" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = "    return ok\n\n\ndef _isle_kol(k, canli):\n"
assert s.count(a) == 1, "isle sonu yok"
F = '''    if ok and canli:                                   # YAMA22: 1. gol anında 'bir gol daha' oranı kaydı
        threading.Thread(target=_gol2_izle, args=(dict(k), dict(kay)), daemon=True).start()
    return ok


GOL2 = os.path.join(KLASOR, "gol2_kayit.jsonl")


def _son_skor(iid):
    try:
        c = sqlite3.connect(f"file:{UDB}?mode=ro", uri=True, timeout=5)
        r = c.execute("SELECT g1, g2 FROM skor WHERE iid=? ORDER BY t DESC LIMIT 1", (iid,)).fetchone()
        c.close()
        return r
    except Exception:
        return None


def _gol2_izle(k, kay):
    """YAMA22: oynanan bahisten sonra 1. gol gelince Volkano 'bir gol daha' (yeni skor + 0.5 Üst) oranı — sadece kayıt"""
    try:
        g0, bas = k["g1"] + k["g2"], time.time()
        r = None
        while time.time() - bas < 5400:
            time.sleep(5)
            r = _son_skor(k.get("iid"))
            if r and r[0] + r[1] > g0:
                break
        else:
            return
        tg, g = time.time(), r[0] + r[1]
        dk = (k.get("dk") or 0) + (tg - k["t"]) / 60
        O = []
        for bek in (0, 30, 60, 120, 180):
            time.sleep(max(0, tg + bek - time.time()))
            r2 = _son_skor(k.get("iid"))
            if r2 and r2[0] + r2[1] > g:
                O.append([bek, "2. gol geldi"]); break
            gb, b = _bahis(dict(k, cz=g + 0.5, g1=r[0], g2=r[1]))
            O.append([bek, b["o"] if gb else None] + ([] if gb else [str(b)[:50]]))
        x = {"t": int(tg), "iid": k.get("iid"), "mac": k["mac"], "kaynak": k.get("kaynak"), "sinyal_skor": f"{k['g1']}-{k['g2']}",
             "gol_skor": f"{r[0]}-{r[1]}", "gol_dk": round(dk), "cizgi": g + 0.5, "oranlar": O, "bahis_key": kay.get("key")}
        with open(GOL2, "a") as f:
            f.write(json.dumps(x, ensure_ascii=False) + "\\n")
        log("GOL2 kayıt", k["mac"], f"{r[0]}-{r[1]} ~{round(dk)}'", "Üst", g + 0.5, O)
    except Exception as ex:
        log("GOL2 hata", repr(ex)[:150])


def _isle_kol(k, canli):
'''
s = s.replace(a, F)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA22: bir gol daha oran kaydı]', 1)
open(p, "w").write(s)
print("YAMA22 OK")
