"""'AcceptOnlyHigherPriceChanges' payin'e nasıl gidiyor — SADECE OKUR (Volkano main.js içinde kullanım yerleri)"""
import re, requests
H = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"}
S = "https://m.volcanobet.me"
h = requests.get(S, headers=H, timeout=15).text
for j in re.findall(r'src="([^"]+\.js[^"]*)"', h):
    t = requests.get(S + "/" + j.lstrip("/"), headers=H, timeout=30).text
    gor = set()
    for d in (r"acceptPriceChanges", r"AcceptPriceChanges\b(?!Range)", r"priceChange[A-Za-z]*\s*:", r"PriceChange[A-Za-z]*\s*:", r"price-change", r"PriceChangesRange", r"priceChangesRange", r"Ticket/payin", r"payin\b"):
        for m in re.finditer(d, t):
            s = t[max(0, m.start() - 260): m.end() + 260]
            k = s[200:320]
            if k in gor: continue
            gor.add(k)
            print(f"\n[{j[:25]}] /{d}/\n   {s}")
            if len(gor) > 45: break
