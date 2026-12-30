"""VOLKANO CANLI AKIŞ (30.12) — toplam gol (pazar 18) oranı ve açık/kapalı bilgisi, sitenin kendi SignalR akışından. Bahis göndermez.
  oran(ai, cizgi) -> (oran, acik, saniye) | None      hazir() -> akış sağlıklı mı (60 sn içinde sunucudan herhangi bir mesaj)
  python3 vk_akis.py sina   -> 5 dk salt okunur sınav: akış doğru mu? (sayfa YENİLENDİĞİ anda sayfayla karşılaştırır)"""
import json, sys, threading, time
from datetime import datetime, timezone
sys.path.insert(0, "/root/Volkano-Sinyal")
import vk_canli_skor as SK

PZ = "18"
CANLI_SN = 30                       # canlı maç listesi kaç sn'de bir yenilenir (yeni maça abonelik)
SAGLIK_SN = 60
TAZE_SN = 10                        # sinyali olan maçta tam liste bu kadar sn'de bir yeniden istenir (kalkan çizgi eskide kalmasın)
O, _kl = {}, threading.Lock()       # ai -> {(bahis, çizgi): [oran, durum, zaman, ham bahis]}
D = {"bagli": False, "son": 0.0, "em": 0, "hata": None, "kopma": 0}
_iste, _abone = set(), set()
_ilgi, _tz = {}, {}                 # ai -> son sorulma / son tam liste isteği
ORNEK = {"ilk": [], "em": [], "sil": [], "yas": []}


def _yas(a):
    try:
        return time.time() - datetime.fromisoformat(str(a)[:19]).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def _isle(o, ilk):
    if isinstance(o, str):
        o = json.loads(o)
    i = o.get("e") or o.get("id")
    if not i or not isinstance(o.get("m"), list):
        return
    y = _yas(o["a"]) if o.get("a") else None
    if y is not None and len(ORNEK["yas"]) < 5000:
        ORNEK["yas"].append((ilk, y))
    with _kl:
        x = {} if ilk else O.get(i, {})
        for m in o["m"]:
            if str(m.get("id")) != PZ:
                continue
            g = ORNEK["sil" if m.get("d") else "ilk" if ilk else "em"]
            if len(g) < 2:
                g.append(json.dumps({**{k: v for k, v in o.items() if k != "m"}, "m": {**m, "b": (m.get("b") or [])[:2]}}, ensure_ascii=False)[:500])
            if m.get("d"):
                x = {}
                continue
            for b in m.get("b") or []:
                try:
                    k = (str(b.get("id")).lower(), float(b.get("bl")))
                except (TypeError, ValueError):
                    continue
                e = x.get(k) or [None, None, 0, {}]
                x[k] = [float(b["od"]) if b.get("od") else e[0], b.get("s") or e[1], time.time(), {**e[3], **b}]
        O[i] = x


def _oturum(liste):
    import websocket
    ng = SK._negotiate(); tok = ng.get("connectionToken") or ng.get("connectionId")
    ws = websocket.create_connection(SK.HUB.replace("https://", "wss://") + f"?id={tok}", timeout=30, header=[f"User-Agent: {SK.UA}"], origin="https://m.volcanobet.me")
    try:
        ws.send(json.dumps({"protocol": "json", "version": 1}) + SK.RS); SK._gonder(ws, "SubscribeToDefault", [], 0)
        with _kl:
            O.clear()
        _abone.clear(); n = 0; t_l = t_p = 0; canli = set()
        D.update(bagli=True, son=time.time(), hata=None); ws.settimeout(1)
        while True:
            now = time.time()
            if now - t_l > CANLI_SN:
                t_l = now
                try:
                    canli = set(liste())
                except Exception as e:
                    D["hata"] = "liste " + repr(e)[:90]
                with _kl:
                    for k in [k for k in O if k not in canli and k not in _iste]:
                        del O[k]
                _abone.intersection_update(canli | _iste)
            yeni = [i for i in canli | set(_iste) if i not in _abone]
            if yeni:
                n += 1; _abone.update(yeni)
                SK._gonder(ws, "SB_EM", [{"events": [{"eventId": i, "marketIds": [PZ]} for i in yeni], "clientType": SK.CLIENT, "lang": SK.LANG}], n)
            tz = [i for i, t in list(_ilgi.items()) if now - t < 60 and i in _abone and now - _tz.get(i, 0) >= TAZE_SN and i not in yeni]
            if tz:
                n += 1; _tz.update({i: now for i in tz})
                SK._gonder(ws, "SB_EM", [{"events": [{"eventId": i, "marketIds": [PZ]} for i in tz], "clientType": SK.CLIENT, "lang": SK.LANG}], n)
            if now - t_p > 15:
                t_p = now; ws.send(json.dumps({"type": 6}) + SK.RS)
            if now - D["son"] > SAGLIK_SN:
                raise ConnectionError("60 sn mesaj yok")
            try:
                ham = ws.recv()
            except websocket.WebSocketTimeoutException:
                continue
            if not ham:
                raise ConnectionError("kapandı")
            D["son"] = time.time()
            for p in ham.split(SK.RS):
                if not p.strip():
                    continue
                m = json.loads(p); tip, hd = m.get("type"), m.get("target")
                if tip == 1 and hd == "EM":
                    D["em"] += 1
                    for a in m.get("arguments") or []:
                        _isle(a, False)
                elif tip == 1 and hd == "EMD":
                    for a in m.get("arguments") or []:
                        a = json.loads(a) if isinstance(a, str) else a
                        with _kl:
                            O[a.get("e") or a.get("id")] = {}
                elif tip == 3:
                    if m.get("error"):
                        raise ConnectionError("abonelik: " + str(m["error"])[:90])
                    r = m.get("result"); r = json.loads(r) if isinstance(r, str) and r[:1] == "{" else r
                    for o in (r.get("e") or []) if isinstance(r, dict) else []:
                        if isinstance(o, dict) and "m" in o:
                            _isle(o, True)
                elif tip == 7:
                    raise ConnectionError("sunucu kapattı")
    finally:
        D["bagli"] = False
        try:
            ws.close()
        except Exception:
            pass


def _liste():
    import iyms_kars as IK
    v, _ = IK._vk_fx()
    F = (v.get("Offer/GetFixtures", [("sportId", 1), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
    return [f["ai"] for f in F if str(f.get("si")) == "1" and f.get("s") == "InProgress"]


def _loop(liste):
    while True:
        try:
            _oturum(liste)
        except Exception as e:
            D.update(hata=repr(e)[:120], kopma=D["kopma"] + 1)
        with _kl:
            O.clear()
        time.sleep(3)


_bas = threading.Lock(); _basladi = False


def basla(liste=_liste):
    global _basladi
    with _bas:
        if not _basladi:
            _basladi = True
            threading.Thread(target=_loop, args=(liste,), daemon=True, name="vk_akis").start()


def hazir():
    return D["bagli"] and time.time() - D["son"] < SAGLIK_SN


def oran(ai, cz, taraf="over"):
    if not hazir():
        return None
    _iste.add(ai)
    with _kl:
        e = (O.get(ai) or {}).get((taraf, float(cz)))
    return (e[0], e[1] == "O", time.time() - e[2]) if e and e[0] else None


def cizgiler(ai):
    """-> {çizgi: {"over"/"under": [oran, durum, zaman, ham]}} · None: akış hazır değil ya da bu maç henüz gelmedi · {}: pazar kapalı/kaldırıldı"""
    if not hazir():
        return None
    _iste.add(ai); _ilgi[ai] = time.time()
    with _kl:
        x = O.get(ai)
        if x is None:
            return None
        out = {}
        for (t, cz), e in x.items():
            out.setdefault(cz, {})[t] = list(e)
        return out


def iz(ai):
    """değişiklik izi: herhangi bir Üst oranı/durumu değişince değişir"""
    c = cizgiler(ai)
    return None if c is None else tuple(sorted((cz, x["over"][0], x["over"][1]) for cz, x in c.items() if "over" in x))


def durum():
    with _kl:
        n = sum(1 for x in O.values() if x)
    return f"{'bağlı' if hazir() else 'BAĞLI DEĞİL'} · abone maç {len(_abone)} · oranı olan {n} · mesaj {D['em']} · kopma {D['kopma']} · hata {D['hata']}"


SINAV = "/root/vk_akis_sinav.json"


def sina():
    import iyms_kars as IK
    v, _ = IK._vk_fx()
    F = (v.get("Offer/GetFixtures", [("sportId", 1), ("phaseFilter", "L"), ("dpId", v.DP_ID)]) or {}).get("f") or []
    L = [f for f in F if str(f.get("si")) == "1" and f.get("s") == "InProgress"]
    ad = lambda f: " - ".join((x.get("n") or "?") if isinstance(x, dict) else str(x) for x in f.get("p") or [])[:38]
    L = sorted(L, key=lambda f: "sim/" in ad(f))[:15]
    if not L:
        sys.exit("canlı futbol yok, maç varken tekrar çalıştır")
    ids = [f["ai"] for f in L]; print(f"izlenen {len(L)} futbol maçı (gerçek {sum('sim/' not in ad(f) for f in L)}), 5 dakika sürer...", flush=True)
    basla(lambda: ids); time.sleep(8)
    son_a, ayni, oranf, durumf, eksik, fazla, yenileme, orn = {}, 0, 0, 0, 0, 0, 0, []
    bit = time.time() + 300
    while time.time() < bit:
        t0 = time.time()
        for f in L:
            try:
                d = v.get("Offer/GetEventMarkets", [("eventIds", f["ai"]), ("dpId", v.DP_ID)])
            except Exception:
                continue
            e = d[0] if isinstance(d, list) and d else (d or {}); a = e.get("a"); y = _yas(a) if a else None
            if y is None or y > 8 or son_a.get(f["ai"]) == a or not hazir():
                continue
            son_a[f["ai"]] = a; yenileme += 1
            S = {}
            for m in e.get("m") or []:
                if str(m.get("id")) == PZ and not m.get("d"):
                    for b in m.get("b") or []:
                        try:
                            S[(str(b.get("id")).lower(), float(b.get("bl")))] = (float(b.get("od") or 0), b.get("s"))
                        except (TypeError, ValueError):
                            pass
            with _kl:
                C = {k: tuple(x) for k, x in (O.get(f["ai"]) or {}).items()}
            for k, (od, s) in S.items():
                if k not in C:
                    if s == "O":
                        eksik += 1; orn.append(f"{ad(f)} {k} sayfa {od} açık, akışta yok")
                elif (C[k][1] == "O") != (s == "O"):
                    durumf += 1; orn.append(f"{ad(f)} {k} sayfa {od}/{s} akış {C[k][0]}/{C[k][1]}")
                elif s == "O" and abs((C[k][0] or 0) - od) > 0.011:
                    oranf += 1; orn.append(f"{ad(f)} {k} sayfa {od} akış {C[k][0]}")
                else:
                    ayni += 1
            for k in C:
                if C[k][1] == "O" and k not in S:
                    fazla += 1; orn.append(f"{ad(f)} {k} akışta açık {C[k][0]}, sayfada yok")
        time.sleep(max(0, 4 - (time.time() - t0)))
    top = ayni + oranf + durumf + eksik + fazla
    print(f"akış: mesaj {D['em']} · kopma {D['kopma']} · hata {D['hata']} · oranı olan maç {sum(1 for i in ids if O.get(i))}/{len(ids)}")
    print(f"sayfa yenilenme anı {yenileme} · karşılaştırılan bahis {top}")
    if top:
        print(f"  AYNI %{100*ayni/top:.1f} · oran farklı {oranf} · açık/kapalı farklı {durumf} · akışta eksik {eksik} · akışta fazla {fazla}")
    for ilk, ad_ in ((True, "ilk abonelik cevabı"), (False, "akış mesajı")):
        Y = sorted(y for k, y in ORNEK["yas"] if k == ilk)
        print(f"  {ad_} yaşı: " + (f"ortanca {Y[len(Y)//2]:.0f} sn · en çok {Y[-1]:.0f} ({len(Y)})" if Y else "damga yok"))
    ok = top >= 50 and ayni / top >= .95 and durumf / top <= .02
    json.dump({"ok": ok, "t": int(time.time()), "top": top, "ayni": ayni, "durum": durumf}, open(SINAV, "w"))
    print("SINAV:", "GEÇTİ" if ok else "GEÇMEDİ", "(en az 50 bahis, %95 aynı, açık/kapalı farkı en çok %2)")
    print("fark örnekleri:"); [print("  ", x) for x in orn[:8]]
    for k in ("ilk", "em", "sil"):
        print(k, "ham:", *(ORNEK[k][:1] or ["-"]))


if __name__ == "__main__" and "sina" in sys.argv:
    sina()
