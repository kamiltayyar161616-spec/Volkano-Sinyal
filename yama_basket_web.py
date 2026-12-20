import re, sys, os
K = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal"
A, B = os.path.join(K, "app.py"), os.path.join(K, "templates", "base.html")
a, b = open(A).read(), open(B).read()
if '@app.route("/basket")' not in a:
    i = a.index('@app.route("/noww")')
    a = a[:i] + '''@app.route("/basket")
def basket_page():
    """20.12 kullanıcı: iddaa canlı basket barem hareketleri (basket_bot.py yazar, sadece okur)"""
    import json as _j
    try:
        d = _j.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "basket_ozet.json")))
    except Exception:
        d = {"at": 0}
    d["yas"] = int(time.time() - d.get("at", 0))
    return render_template("basket.html", d=d, active_page="basket")


''' + a[i:]
if 'href="/basket"' not in b:
    m = re.search(r'^([ \t]*)<a href="/noww"[^\n]*\n', b, flags=re.M)
    assert m, "menüde NOWW yok"
    b = b[:m.end()] + f'{m.group(1)}<a href="/basket" class="{{{{ \'active\' if active_page == \'basket\' else \'\' }}}}"><span class="ic">🏀</span>Basket</a>\n' + b[m.end():]
open(A, "w").write(a); open(B, "w").write(b)
print("YAMA-BASKET-WEB TAMAM")
