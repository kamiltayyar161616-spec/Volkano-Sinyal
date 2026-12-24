"""YAMA-IUZ-WEB (25.12): SAHA'ya 'Uzlaşı × iddaa' sekmesi (/iddaa-uzlasi) + menüde Basket'in yanına. Diğer sekmelere dokunmaz."""
import os, re, sys
K = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal"
A, B = os.path.join(K, "app.py"), os.path.join(K, "templates", "base.html")
a, b = open(A).read(), open(B).read()
if '@app.route("/iddaa-uzlasi")' not in a:
    i = a.index('@app.route("/iddaa-sinyal")')
    a = a[:i] + '''@app.route("/iddaa-uzlasi")
def iddaa_uzlasi_page():
    """25.12 kullanıcı: Uzlaşı'nın iddaa versiyonu — iddaa canlıda bir seçeneği 10+ büronun uzlaşısından fazla kısarsa sinyal (iddaa_uzlasi.py)"""
    try:
        import iddaa_uzlasi
        d = iddaa_uzlasi.sayfa()
    except Exception as ex:
        d = {"G": [], "B": [], "karne": [], "yas": None, "iddaa": 0, "eslesen": 0, "hata": str(ex)[:200]}
    d["sekme"] = "bitenler" if request.args.get("sekme") == "bitenler" else "canli"
    return render_template("iddaa_uzlasi.html", d=d, active_page="iddaauzlasi")


''' + a[i:]
if 'href="/iddaa-uzlasi"' not in b:
    m = re.search(r'^([ \t]*)<a href="/basket"[^\n]*\n', b, flags=re.M)
    assert m, "menüde Basket yok"
    b = b[:m.end()] + f'{m.group(1)}<a href="/iddaa-uzlasi" class="{{{{ \'active\' if active_page == \'iddaauzlasi\' else \'\' }}}}"><span class="ic">🚦</span>Uzlaşı iddaa</a>\n' + b[m.end():]
open(A, "w").write(a); open(B, "w").write(b)
print("YAMA-IUZ-WEB TAMAM")
