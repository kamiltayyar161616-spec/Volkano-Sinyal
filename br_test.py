"""YAMA14 testi — SADECE OKUR: canlı 5 iddaa futbol maçını Betradar numarasıyla Volkano'da bulur (bahis yok)"""
import sys; sys.path.insert(0, "/root/Volkano-Sinyal")
import ucuz_bot as U, vk_canli as K
E = [e for e in U.SI.get("https://sportsbookv2.iddaa.com/sportsbook/events?st=1&type=0&version=0&live=true", timeout=15).json()["data"]["events"] if e.get("il")]
n = 0
for e in E[:12]:
    pz, ev, m = K._vk_betradar({"iid": e["i"], "mac": f"{e['hn']} - {e['an']}"})
    if pz:
        n += 1; print("  ✓", e["hn"], "-", e["an"], "->", m["ev"], "-", m["dep"], "· Üst çizgileri", sorted((pz.get("18") or {}).keys())[:6])
print(f"denenen {min(12, len(E))} · bulunan {n}")
