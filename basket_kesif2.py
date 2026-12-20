"""20.12: basket keşif 2 — SADECE OKUR. iddaa basket olayları (st=2), canlı + maç öncesi pazar yapısı; live-stats-predictor basket kaynağı."""
import json, subprocess, sys
sys.path.insert(0, "/root/Volkano-Sinyal")
import ucuz_bot as U
b = U.B()
print("futbol EVENTS adresi:", b.EVENTS)
for st, tip in ((2, 1), (2, 0)):
    u = f"https://sportsbookv2.iddaa.com/sportsbook/events?st={st}&type={tip}&version=0"
    try:
        E = U.SI.get(u, timeout=15).json().get("data", {}).get("events", [])
    except Exception as ex:
        print(u, "HATA", ex); continue
    canli = [e for e in E if e.get("il")]
    print(f"\nst={st} type={tip}: {len(E)} olay · canlı {len(canli)} · sid {sorted(set(e.get('sid') for e in E))[:5]}")
    for e in (canli or E)[:4]:
        print("  ", e.get("i"), e.get("hn"), "-", e.get("an"), "| il", e.get("il"), "| d", e.get("d"))
    ornek = (canli or E)[:1]
    if ornek:
        d = U.SI.get(f"https://sportsbookv2.iddaa.com/sportsbook/event/{ornek[0]['i']}", timeout=10).json().get("data") or {}
        print("   sc:", json.dumps(d.get("sc"), ensure_ascii=False)[:300])
        M = d.get("m", [])
        print("   pazar sayısı:", len(M))
        for m in M[:45]:
            print("    st", m.get("st"), "| sov", m.get("sov"), "| s", m.get("s"), "|", [(x.get("n"), x.get("odd")) for x in (m.get("o") or [])][:3])
print("\n--- live-stats-predictor basket kaynakları")
print(subprocess.run("cd /root/live-stats-predictor && ls | head -30 && grep -l -i -E 'basket|nba' *.py */*.py 2>/dev/null | head; grep -h -o -i -E 'https?://[a-z0-9./_-]*(basket|nowgoal|7m|volcano)[a-z0-9./_?=&-]*' *.py */*.py 2>/dev/null | sort -u | head -15", shell=True, capture_output=True, text=True).stdout)
