"""30.12 BetMines keşfi (SADECE OKUR): robots.txt + sitenin herkese açık JS dosyalarında geçen veri adresleri. Giriş/premium alanına dokunmaz, veri adreslerini çağırmaz."""
import re, urllib.request, urllib.error
from urllib.parse import urljoin
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36"}


def al(u, n=6_000_000):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20) as f:
            return f.status, f.read(n).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return repr(e)[:80], ""


for u in ("https://betmines.com/robots.txt", "https://api.soltekmines.com/robots.txt"):
    s, t = al(u); print("==", u, s); print("\n".join(t.splitlines()[:25]) if not t.lstrip().startswith("<") else "(robots dosyası yok, sayfa döndü)")
s, h = al("https://betmines.com/"); print("\n== ana sayfa", s, len(h))
J = {urljoin("https://betmines.com/", x) for x in re.findall(r'(?:src|href)=["\']([^"\']+\.js[^"\']*)', h)}
J = [j for j in J if "betmines" in j or "soltek" in j or "digitaloceanspaces" in j][:25]
A, Y, W = set(), set(), set()
for j in J:
    s, t = al(j)
    A |= set(re.findall(r"https?://[a-z0-9.-]*(?:soltekmines|betmines)[a-z0-9./_-]*", t)); W |= set(re.findall(r"wss?://[a-zA-Z0-9./_-]+", t))
    Y |= {y for y in re.findall(r'["\'`](/?(?:api|betmines|v\d|fixtures?|live|odds|matches|scanner|trends|statistics|stats|predictions?)/[A-Za-z0-9_/${}.?=&-]{2,90})["\'`]', t)}
print(f"JS dosyası {len(J)}\n\n== sunucular"); print("\n".join(sorted(A)[:20]) or "yok"); print("\n== anlık bağlantı (wss)"); print("\n".join(sorted(W)[:10]) or "yok")
print(f"\n== veri yolları ({len(Y)})"); print("\n".join(sorted(Y)[:70]) or "yok")
