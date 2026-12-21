"""Volkano sonuç servisi keşfi — SADECE OKUR: site kodunda Results çağrısının biçimi + env adresi + biten bir basket maçıyla deneme"""
import re, sys, json, sqlite3, requests
sys.path.insert(0, "/root/Volkano-Sinyal"); import vk_canli as K
V = K.V
print("sport.api.results =", V.env("sport.api.results"))
H = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
S = "https://m.volcanobet.me/"
h = requests.get(S, headers=H, timeout=15).text
rt = requests.get(S + next(j for j in re.findall(r'src="([^"]+\.js[^"]*)"', h) if j.startswith("runtime")), headers=H, timeout=20).text
P = set(re.findall(r'"?([A-Za-z0-9_\-]+)"?:"([0-9a-f]{16})"', rt))
gor = 0
for ad, hs in sorted(P, key=lambda x: "ticket" not in x[0]):
    try:
        t = requests.get(f"{S}{ad}.{hs}.js", headers=H, timeout=20).text
    except Exception:
        continue
    for m in re.finditer(r"api/public/Results", t):
        print(f"\n[{ad[:30]}]\n  ", t[max(0, m.start() - 700): m.end() + 900]); gor += 1
    if gor >= 2:
        break
