"""YAMA-IDD-SONUC (24.12 kullanıcı: "iddaa sinyalde açık kupon istemiyorum"): sonuç kaynağına Volkano sonuç servisi eklenir.
- Maç sürerken iddaa detayından Betradar no (bri) alınıp data/iddaa_sinyal.db 'bri' tablosuna yazılır (maç bitince iddaa detayı siliniyor).
- Sinyal sonucu sırası: iddaa resmi -> VOLKANO (sr:match:bri, birebir) -> Goaloo -> NowGoal -> bulanık.
- Sinyale bağlı OLMAYAN açık kuponlar (anahtar 'iid|YÖN|skor') da Volkano sonucuyla kupon_kapat() ile kapanır.
Karne / sanal kupon hesabı DEĞİŞMEZ — sadece sonuç bulma."""
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/iddaa_sinyal.py"
s = open(p).read()
if "YAMA-IDD-SONUC" in s:
    print("zaten uygulanmış"); sys.exit(0)
F = '''_BRI_DENE = {}   # YAMA-IDD-SONUC: iid -> son deneme zamanı (bulunamayanı 10 dk'da bir dene)


def _bri_al(c, iid):
    """YAMA-IDD-SONUC: maç sürerken iddaa detayından Betradar no -> bri tablosu"""
    try:
        c.execute("CREATE TABLE IF NOT EXISTS bri (iid INTEGER PRIMARY KEY, bri TEXT)")
        if not iid or c.execute("SELECT 1 FROM bri WHERE iid=?", (iid,)).fetchone() or time.time() - _BRI_DENE.get(iid, 0) < 600:
            return
        _BRI_DENE[iid] = time.time()
        url = f"https://sportsbookv2.iddaa.com/sportsbook/event/{iid}"
        try:
            import ucuz_bot as _U                       # aynı iddaa oturumu (başlıklar)
            d = _U.SI.get(url, timeout=8).json().get("data") or {}
        except Exception:
            import requests
            d = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 10) Chrome/120 Mobile Safari/537.36"}).json().get("data") or {}
        if d.get("bri"):
            c.execute("INSERT OR IGNORE INTO bri VALUES (?,?)", (iid, str(d["bri"])))
    except Exception:
        pass


_VK_LOG = set()


def _vk_sonuc(c, iid):
    """YAMA-IDD-SONUC: Volkano sonuç servisi (Betradar birebir) -> (ev, dep) maç sonu ya da None"""
    try:
        c.execute("CREATE TABLE IF NOT EXISTS bri (iid INTEGER PRIMARY KEY, bri TEXT)")
        r = c.execute("SELECT bri FROM bri WHERE iid=?", (iid,)).fetchone()
        if not r:
            return None
        import requests
        P = (requests.get(f"https://sportfeedresultsapi.xtreme.bet/api/public/Results/Sport/sr:match:{r[0]}", timeout=10).json() or {}).get("periods") or []
        if r[0] not in _VK_LOG and P:
            _VK_LOG.add(r[0])
            log("Volkano sonuç", iid, r[0], [(p.get("type"), p.get("typeName"), p.get("homeScore"), p.get("awayScore")) for p in P])
        ft = next((p for p in P if p.get("type") == 100 or str(p.get("typeName", "")).lower().replace(" ", "") in ("fulltime", "regulartime")), None)
        if not ft:
            return None
        return int(ft["homeScore"]), int(ft["awayScore"])
    except Exception:
        return None


def gol_izle(c):'''
R = [("def gol_izle(c):", F),
     ("        sg = sonraki_gol(L, t, g1, g2, simdi=now)\n",
      "        _bri_al(c, iid)   # YAMA-IDD-SONUC\n        sg = sonraki_gol(L, t, g1, g2, simdi=now)\n"),
     ("        except Exception:\n            r = None\n        if not (r and r[0] is not None) and mac and t > time.time() - 3 * 86400:\n",
      "        except Exception:\n            r = None\n        if not (r and r[0] is not None):\n            r = _vk_sonuc(c, iid)   # YAMA-IDD-SONUC: Volkano (Betradar birebir)\n"
      "        if not (r and r[0] is not None) and mac and t > time.time() - 3 * 86400:\n"),
     ("    try:\n        from kupon_tara import tara\n",
      "    for key, kt in c.execute(\"SELECT key, t FROM kupon WHERE durum='açık' AND t > ?\", (now - 7 * 86400,)).fetchall():   # YAMA-IDD-SONUC\n"
      "        try:\n"
      "            kiid = int(str(key).split('|')[0])\n"
      "        except ValueError:\n"
      "            continue\n"
      "        if now - kt < 4 * 3600:\n"
      "            _bri_al(c, kiid)\n"
      "        elif now - kt > 5400:\n"
      "            r = _vk_sonuc(c, kiid)\n"
      "            if r:\n"
      "                kupon_kapat(c, key, r[0], r[1])\n"
      "    try:\n        from kupon_tara import tara\n")]
for a, b in R:
    assert s.count(a) == 1, f"bulunamadı ({s.count(a)}): {a[:60]!r}"
    s = s.replace(a, b, 1)
open(p, "w").write(s)
print("YAMA-IDD-SONUC OK")
