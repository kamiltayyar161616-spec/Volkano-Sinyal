"""YAMA-ERKEN-DBG (21.12): erken uyarı neden hiç tetiklenmiyor? 15 dk'da bir log: kaç kez çağrıldı, kaç maçta en az 1 çizgi ≤0.60,
kaç kez 'güç<2 ve ≤0.60 çizgi ≥2' (bir tur) görüldü, en yüksek yakın çizgi sayısı. Sadece log, davranış değişmez."""
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "/root/Volkano-Sinyal/ucuz_bot.py"
s = open(p).read()
assert "YAMA-ERKEN-DBG" not in s
R = [("    a = (iid, g1, g2)\n    if n_sin >= ER_HEDEF or n_yak < ER_HEDEF:\n",
      "    a = (iid, g1, g2)\n    D = _ER.setdefault(\"dbg\", {\"t\": 0, \"cagri\": 0, \"yak1\": 0, \"tur1\": 0, \"max\": 0})   # YAMA-ERKEN-DBG\n"
      "    D[\"cagri\"] += 1; D[\"yak1\"] += n_yak >= 1; D[\"max\"] = max(D[\"max\"], n_yak); D[\"tur1\"] += (n_sin < ER_HEDEF and n_yak >= ER_HEDEF)\n"
      "    if n_sin >= ER_HEDEF or n_yak < ER_HEDEF:\n"),
     ("    Y, _ER[\"yeni\"] = _ER[\"yeni\"], []\n",
      "    D = _ER.get(\"dbg\")\n    if D and now - D[\"t\"] >= 900:                       # YAMA-ERKEN-DBG\n"
      "        log(f\"ERKEN-DBG 15dk: çağrı {D['cagri']} · ≥1 yakın çizgi {D['yak1']} · şart (bir tur) {D['tur1']} · en çok yakın çizgi {D['max']}\")\n"
      "        _ER[\"dbg\"] = {\"t\": now, \"cagri\": 0, \"yak1\": 0, \"tur1\": 0, \"max\": 0}\n"
      "    Y, _ER[\"yeni\"] = _ER[\"yeni\"], []\n")]
for a, b in R:
    assert s.count(a) == 1, "yok: " + a[:50]
    s = s.replace(a, b)
open(p, "w").write(s)
print("YAMA-ERKEN-DBG TAMAM")
