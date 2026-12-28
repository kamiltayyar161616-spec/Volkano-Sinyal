"""YAMA-UBK-WEB (29.12): SAHA'ya 'Uzlaşı Basket' sekmesi (/uzlasi-basket), menüde 'Uzlaşı iddaa'nın yanına. Diğer sekmelere dokunmaz."""
import os, re, sys
K = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal"
A, B = os.path.join(K, "app.py"), os.path.join(K, "templates", "base.html")
a, b = open(A).read(), open(B).read()
ROTA = '''@app.route("/uzlasi-basket")
def uzlasi_basket_page():
    """29.12 kullanıcı: Uzlaşı basket — canlı toplam Alt/Üst (uzlasi_basket.py)"""
    try:
        import uzlasi_basket
        d = uzlasi_basket.sayfa()
    except Exception as ex:
        d = {"G": [], "B": [], "karne": [], "yas": None, "iddaa": 0, "uz": 0, "hata": str(ex)[:200]}
    d["sekme"] = "bitenler" if request.args.get("sekme") == "bitenler" else "canli"
    return render_template("uzlasi_basket.html", d=d, active_page="uzlasibasket")


'''
if '@app.route("/uzlasi-basket")' not in a:
    i = a.index('@app.route("/iddaa-uzlasi")')
    a = a[:i] + ROTA + a[i:]
if 'href="/uzlasi-basket"' not in b:
    m = re.search(r'^([ \t]*)<a href="/iddaa-uzlasi"[^\n]*\n', b, flags=re.M)
    assert m, "menüde Uzlaşı iddaa yok"
    b = b[:m.end()] + m.group(1) + '<a href="/uzlasi-basket" class="{{ \'active\' if active_page == \'uzlasibasket\' else \'\' }}"><span class="ic">🏀</span>Uzlaşı basket</a>\n' + b[m.end():]
open(A, "w").write(a); open(B, "w").write(b)
print("YAMA-UBK-WEB TAMAM")
