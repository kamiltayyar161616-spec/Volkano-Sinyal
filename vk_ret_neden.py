"""Volkano ret gerekçesi (sadece okur): vk_canli içinde GetMyTicketDetails kullanan fonksiyonu bulup verilen biletlerin TAM cevabını basar"""
import sys, json, inspect
sys.path.insert(0, "/root/Volkano-Sinyal"); import vk_canli as V
F = [f for n, f in inspect.getmembers(V, inspect.isfunction) if "GetMyTicketDetails" in inspect.getsource(f)]
print("fonksiyon:", [f.__name__ + str(inspect.signature(f)) for f in F])
for tk in sys.argv[1:]:
    for f in F:
        try:
            r = f(tk) if len(inspect.signature(f).parameters) == 1 else None
            if r is not None:
                print(tk, json.dumps(r, ensure_ascii=False, default=str)[:3000]); break
        except Exception as ex:
            print(tk, f.__name__, "hata", repr(ex)[:200])
