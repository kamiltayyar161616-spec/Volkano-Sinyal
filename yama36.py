"""YAMA36 (29.12 kullanıcı): skor değişti / Volkano'da gol olmuş -> bot tekrar denemeyi HEMEN bırakır.
iddaa skoru geç güncellendiği için _skor_ayni yetmiyor: Volkano'da en düşük Üst çizgisi > sinyal çizgisi görüldüğü an (YAMA35 _GOL_KAYITLI'ya yazılır)
ret döngüsü biter. DIREKT dosyası 29.12'de silindi (skor değişince vazgeçme geri açık)."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA36" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = "and time.time() < son and deneme < RED_MAX:"
assert s.count(a) == 1, f"ret döngüsü koşulu {s.count(a)} yerde"
s = s.replace(a, "and time.time() < son and deneme < RED_MAX and (k.get(\"key\") or f\"{k.get('iid')}|{k.get('t')}\") not in _GOL_KAYITLI:   # YAMA36: gol olmuşsa bırak", 1)
s = s.replace('"""VOLKANO CANLI BOT', '"""VOLKANO CANLI BOT [YAMA36: gol olunca denemeyi bırak]', 1)
open(p, "w").write(s)
print("YAMA36 OK")
