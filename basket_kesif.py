"""20.12 kullanıcı: SAHA Basket sekmesi ön keşfi — SADECE OKUR. iddaa canlı basketbol maçları + pazar yapısı + sunucudaki basket veri kaynakları."""
import json, os, re, subprocess, sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import ucuz_bot as U

b = U.B()
E = b.s.get(b.EVENTS, timeout=15).json().get("data", {}).get("events", [])
from collections import Counter
print("iddaa olay sayısı:", len(E), "| spor (sid) dağılımı canlı:", Counter(e.get("sid") for e in E if e.get("il")).most_common(8))
B_ = [e for e in E if e.get("il") and e.get("sid") == 2]
print("canlı basket:", len(B_))
for e in B_[:5]:
    print(" ", e.get("i"), e.get("hn"), "-", e.get("an"), "| anahtarlar:", sorted(e.keys())[:20])
if B_:
    d = U.SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{B_[0]['i']}", timeout=10).json().get("data") or {}
    print("\nörnek maç sc:", json.dumps(d.get("sc"), ensure_ascii=False)[:400])
    M = d.get("m", [])
    print("pazar sayısı:", len(M))
    for m in M[:60]:
        print("  st", m.get("st"), "| sov", m.get("sov"), "| s", m.get("s"), "|", [(x.get("n"), x.get("odd")) for x in (m.get("o") or [])][:4])
print("\n--- sunucuda basket kaynakları")
print(subprocess.run("cd /root && ls -d */ | head -30; grep -l -i -E 'basket|basketbol|nba' /root/Volkano-Sinyal/*.py 2>/dev/null | head -15; systemctl list-units --type=service --no-legend | grep -i -E 'basket|oracle' | head", shell=True, capture_output=True, text=True).stdout)
