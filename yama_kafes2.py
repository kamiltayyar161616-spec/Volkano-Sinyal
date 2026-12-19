import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "kafes λ" not in s, "zaten var"
R = [("KF_SURE = 360        # 19.12: kafes — her maçın son 6 dk iddaa görüntüsü RAM'de",
      "KF_SURE = 600        # 19.12: kafes — her maçın son 10 dk iddaa görüntüsü RAM'de"),
     ('    _ADIL[str(iid)] = {"t": now, "g": [g1, g2], "dk": dk, "a": A}\n',
      '    _ADIL[str(iid)] = {"t": now, "g": [g1, g2], "dk": dk, "a": A}\n'
      '    L = _KF.get(iid)                                  # 19.12: kafes λ — anlık görüntüye Pinnacle gol beklentisi (sonradan her çizginin değeri hesaplanır)\n'
      '    if L and L[-1][0] == now and len(L[-1]) == 6:\n'
      '        L[-1].append(round(lam, 4))\n')]
for a, b in R:
    assert s.count(a) == 1, "yok: " + a[:40]
    s = s.replace(a, b)
open(p, "w").write(s)
print("YAMA-KAFES2 TAMAM")
