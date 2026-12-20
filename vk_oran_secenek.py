"""Volkano 'sadece yükselen oran' seçeneği keşfi — SADECE OKUR (sitenin JS dosyalarında payin seçeneklerini arar, bahis yok)"""
import sys, re, json, inspect
sys.path.insert(0, "/root/Volkano-Sinyal"); import vk_canli as K, requests
V = K.V
src = inspect.getsource(K) + inspect.getsource(V)
print("== bottaki payin alanları ==")
for m in re.finditer(r".{0,120}AcceptPriceChange.{0,160}", src): print("  ", m.group(0).strip()[:280])
E = {}
for k in ("sport.api.integration", "tenant.id", "site.url", "web.url", "app.url", "base.url", "cdn.url"):
    try: E[k] = V.env(k)
    except Exception: pass
print("env:", E)
H = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
U = set(x for x in re.findall(r"https?://[a-z0-9.\-]+", src) if "volcan" in x or "xtreme" in x)
print("adresler:", U)
DESEN = re.compile(r".{0,160}(AcceptPriceChange|acceptPriceChange|OddsChange|oddsChange|PriceChange|priceChange|acceptHigher|AcceptHigher|onlyHigher|OnlyHigher|HigherOdds|higherOdds|OddsAcceptance|oddsAcceptance).{0,200}")
bul = {}
for site in U:
    try:
        h = requests.get(site, headers=H, timeout=15).text
    except Exception as ex:
        print("ERR", site, repr(ex)[:60]); continue
    js = set(re.findall(r'src="([^"]+\.js[^"]*)"', h))
    print(site, "js", len(js))
    for j in list(js)[:40]:
        u = j if j.startswith("http") else site.rstrip("/") + "/" + j.lstrip("/")
        try:
            t = requests.get(u, headers=H, timeout=20).text
        except Exception:
            continue
        for m in DESEN.finditer(t):
            s = m.group(0)
            if s not in bul:
                bul[s] = u
for s, u in list(bul.items())[:40]:
    print("\n--", u.split("/")[-1][:50]); print("  ", s[:380])
print("\nbulunan", len(bul))
