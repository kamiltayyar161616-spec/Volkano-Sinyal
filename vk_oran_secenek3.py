"""Volkano payin gövdesinde fiyat değişikliği alanı — SADECE OKUR. Angular tembel yüklenen parçaları (chunk) da tarar."""
import re, requests
H = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
S = "https://m.volcanobet.me/"
h = requests.get(S, headers=H, timeout=15).text
ana = re.findall(r'src="([^"]+\.js[^"]*)"', h)
dosya = {}
for j in ana:
    dosya[j] = requests.get(S + j.lstrip("/"), headers=H, timeout=30).text
rt = next((t for j, t in dosya.items() if j.startswith("runtime")), "")
parca = set(re.findall(r'"?([A-Za-z0-9_\-]+)"?:"([0-9a-f]{16})"', rt))
print("ana", ana, "· parça", len(parca))
for i, hs in sorted(parca, key=lambda x: not any(k in x[0].lower() for k in ("ticket", "betslip", "sport", "slip"))):
    for ad in (f"{i}.{hs}.js",):
        try:
            r = requests.get(S + ad, headers=H, timeout=20)
            if r.status_code == 200: dosya[ad] = r.text
        except Exception: pass
print("indirilen", len(dosya))
D = [r"[A-Za-z_$.]*AcceptOnlyHigherPriceChanges(?!=\")", r"AcceptPriceChanges\s*:", r"acceptPriceChanges", r"[Pp]riceChange[A-Za-z]*\s*[:=]", r"[Tt]icket/payin", r"\.AcceptPriceChangesRange(?!=)", r"priceChangeRange|PriceChangeRange|[Rr]angePercent"]
gor = set(); n = 0
for ad, t in dosya.items():
    for d in D:
        for m in re.finditer(d, t):
            s = t[max(0, m.start() - 300): m.end() + 300]
            k = s[250:360]
            if k in gor or 'f.AcceptOnlyHigherPriceChanges="' in s[280:330]: continue
            gor.add(k); n += 1
            print(f"\n[{ad[:28]}] /{d}/\n   {s}")
            if n > 30: raise SystemExit
