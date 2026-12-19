"""19.12 kullanıcı: Volkano botu + sinyal kaynakları özeti — durum_rapor.py içinden çağrılır (durum dalına 'vk_bot' anahtarı).
SADECE OKUR: /root/volkano-bot/iddaa_oynanan.jsonl, iddaa_sinyal.db, ucuz_bot.db, journalctl. Hiçbir şeyi değiştirmez."""
import json
import os
import sqlite3
import subprocess
import time

KOK = os.path.dirname(os.path.abspath(__file__))
KAYIT = "/root/volkano-bot/iddaa_oynanan.jsonl"


def _ro(ad):
    return sqlite3.connect(f"file:{os.path.join(KOK, 'data', ad)}?mode=ro", uri=True, timeout=10)


def _jr(birim, n=40, grep=None):
    try:
        o = subprocess.run(["journalctl", "-u", birim, "-n", str(n * 5 if grep else n), "--no-pager", "-o", "cat"],
                           capture_output=True, text=True, timeout=20).stdout.splitlines()
        if grep:
            o = [x for x in o if any(g in x for g in grep)]
        return o[-n:]
    except Exception as e:
        return [repr(e)[:200]]


def rapor():
    now = time.time()
    J = []
    try:
        for x in open(KAYIT):
            try:
                j = json.loads(x)
            except ValueError:
                continue
            if j.get("t", 0) > now - 6 * 3600:
                J.append(j)
    except FileNotFoundError:
        pass
    B = [{"saat": time.strftime("%H:%M:%S", time.gmtime(j["t"] + 10800)), "mac": j.get("mac"), "kaynak": j.get("kaynak"), "skor": j.get("skor"),
          "cz": j.get("cz"), "gond": j.get("o"), "kabul": j.get("kabul_oran"), "sinir": j.get("alt_oran"), "durum": j.get("durum"),
          "neden": str(j.get("neden") or j.get("son_durum") or "")[:120], "gecikme": j.get("gecikme_sn"), "deneme": j.get("deneme"),
          "onay": (j.get("durumlar") or [[None]])[-1][0] if j.get("durumlar") else None} for j in J]
    oz = {}
    for j in J:
        k = f"{(j.get('kaynak') or '?').split(' düşüş')[0]} · {j.get('durum')}"
        oz[k] = oz.get(k, 0) + 1
    gor = {j.get("key") for j in J} | {("mac", j.get("iid"), j.get("skor")) for j in J}
    kacan = []
    try:
        c = _ro("iddaa_sinyal.db")
        for k, t, mac, dk, g1, g2, iid in c.execute("SELECT key, COALESCE(t_ek,t), mac, dk, g1, g2, iid FROM s WHERE tip='ana' AND dk<31 AND COALESCE(t_ek,t)>?", (now - 6 * 3600,)):
            if k not in gor:
                kacan.append({"kaynak": "iddaa_sinyal", "saat": time.strftime("%H:%M", time.gmtime(t + 10800)), "mac": mac, "dk": dk, "skor": f"{g1}-{g2}"})
        c.close()
    except Exception as e:
        kacan.append({"hata": repr(e)[:150]})
    try:
        c = _ro("ucuz_bot.db")
        K = {}
        for t, iid, mac, dk, g1, g2 in c.execute("SELECT t, iid, mac, dk, g1, g2 FROM iz WHERE sinyal LIKE 'Üst%' AND t>? ORDER BY t", (now - 6 * 3600,)):
            a = (iid, g1, g2)
            if a in K and t - K[a]["t"] <= 40:
                K[a]["n"] += 1
            elif a not in K:
                K[a] = {"t": t, "mac": mac, "dk": dk, "n": 1}
        for (iid, g1, g2), x in K.items():
            if x["n"] >= 2 and f"U|{iid}|{g1}-{g2}" not in gor and ("mac", iid, f"{g1}-{g2}") not in gor:
                kacan.append({"kaynak": f"ucuz güç {x['n']}", "saat": time.strftime("%H:%M", time.gmtime(x["t"] + 10800)), "mac": x["mac"],
                              "dk": x["dk"], "skor": f"{g1}-{g2}"})
        ek = {}
        for tb in ("on_iz", "kafes"):
            try:
                ek[tb] = c.execute(f"SELECT COUNT(*), MAX(t) FROM {tb}").fetchone()
            except sqlite3.OperationalError:
                pass
        c.close()
    except Exception as e:
        ek = {"hata": repr(e)[:150]}
    return {"bahisler": B[-60:], "ozet_6s": oz, "kacan_6s": kacan[-40:], "kayit_tablolari": ek,
            "vk_canli_log": _jr("vk-canli", 40), "ucuz_bot_hata": _jr("ucuz-bot", 15, grep=("HATA", "Traceback", "Error", "hata"))}


if __name__ == "__main__":
    print(json.dumps(rapor(), ensure_ascii=False, indent=1)[:4000])
