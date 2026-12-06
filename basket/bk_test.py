"""06.12: yeni BasketOracle veri katmanını (NowGoal + 1xBet) CANLI siteye dokunmadan dener. SADECE OKUR.
Önbellek /tmp/ng_test'e yazılır. Kullanım:
  python3 basket/bk_test.py /root/sofa-proxy [maç_sayısı=30]"""
import os, sys, time, datetime
os.environ.setdefault("BASKET_CACHE", "/tmp/ng_test")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import basketball_api as B

SP = sys.argv[1] if len(sys.argv) > 1 else "/root/sofa-proxy"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 30

ids = B._sitemap()
print(f"sitemap: {len(ids)} basketbol maçı")
t0 = time.time()
A = []
for mid in ids[:N]:
    an = B.analiz(mid)
    if an:
        A.append(an)
    time.sleep(0.4)
print(f"{len(A)}/{min(N, len(ids))} analiz sayfası okundu ({time.time() - t0:.0f} sn) · geçmişi dolu: {sum(1 for a in A if a['v1'] and a['v2'])}")
for a in A[:6]:
    print(f"  {a['mid']} {a['ko']} [{a['state']}] {a['home']} - {a['away']} ({a['lig']}) skor {a['h']}-{a['a']} · çizgi AH {a['ah_line']} OU {a['ou_line']} · geçmiş {len(a['v1'])}/{len(a['v2'])}")

E = B._xb_bulten()
print(f"\n1xBet basketbol bülteni: {len(E)} maç")
for tz in (8, 0, 1):
    n = 0
    for a in A:
        if not a.get("ko") or a.get("state") == -1:
            continue
        t = datetime.datetime.fromisoformat(a["ko"]).timestamp() + (8 - tz) * 3600
        if any(abs(g["S"] - t) <= 1800 and B._benz(a["home"], g["O1"]) >= .55 and B._benz(a["away"], g["O2"]) >= .55 for g in E):
            n += 1
    print(f"  NowGoal saati GMT+{tz} kabul edilirse 1xBet ile eşleşen: {n}")

bugun = (datetime.datetime.utcnow() + datetime.timedelta(hours=B.TZ_OFFSET)).strftime("%Y-%m-%d")
F = B.get_fixtures_by_date(bugun)
print(f"\nfikstür {bugun} (TR): {len(F)} maç (önbellekte olanlar; işçi arka planda kalanları tamamlar)")
for m in F[:8]:
    print(f"  {m['time']} [{m['status']}] {m['home_team']} - {m['away_team']} · {m['league']}")

sys.path.insert(0, SP)
try:
    import value_hunting_basket as vh
except Exception as e:
    vh = None
    print("value_hunting_basket yüklenemedi:", e)
print("\n== uçtan uca (model + 1xBet oranı), başlamamış maçlar")
k = 0
for m in F:
    if m["status"] != "upcoming":
        continue
    d = B.get_match_data(m["home_id"], m["away_id"], m["league_key"])
    o = B.get_odds(m["match_id"])
    sat = f"  {m['time']} {m['home_team']} - {m['away_team']} · geçmiş {len(d['home_general'])}/{len(d['home_venue'])}/{len(d['away_general'])}/{len(d['away_venue'])}"
    if vh and d["home_general"] and d["away_general"]:
        r = vh.run_value_hunting(d["home_general"], d["home_venue"], d["away_general"], d["away_venue"])
        sat += f" · MODEL 1/2 %{r.get('prob_home')}/%{r.get('prob_away')} toplam {r.get('exp_total')}"
    sat += f" · 1xBet MS {o.get('odd_home')}/{o.get('odd_away')} AH {o.get('ah_line')} ({o.get('ah_home')}/{o.get('ah_away')}) OU {o.get('ou_line')} ({o.get('ou_over')}/{o.get('ou_under')}) İY {o.get('iy_ou_line')} · NG çizgi AH {o.get('ng_ah_line')} OU {o.get('ng_ou_line')}"
    print(sat)
    k += 1
    if k >= 6:
        break
