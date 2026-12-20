import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "kafes3" not in s, "zaten var"
a = "        A = [i for i in _KF if isinstance(i, int) and len(_KF[i]) >= 10]\n"
assert s.count(a) == 1, "kontrol satırı yok"
s = s.replace(a, "        A = [i for i in _KF if isinstance(i, int) and len(_KF[i]) >= 10 and now - _KF[i][-1][0] <= 60]   # kafes3: sadece şu an taranan maç\n")
a = "    gor = set()\n    for iid, kay, ana in Y:\n"
assert s.count(a) == 1, "gor yok"
s = s.replace(a, "    for k in [k for k in _KF if isinstance(k, int) and (not _KF[k] or now - _KF[k][-1][0] > KF_SURE)]:   # kafes3: bitmiş maçları RAM'den at\n        del _KF[k]\n" + a)
open(p, "w").write(s)
print("YAMA-KAFES3 TAMAM")
