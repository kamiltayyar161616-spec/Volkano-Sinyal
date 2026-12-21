"""YAMA24 (21.12): Betradar eşleşme log satırı her 5 sn'de tekrar ediyordu -> her maç için bir kez."""
import sys
p = "/root/Volkano-Sinyal/vk_canli.py" if len(sys.argv) < 2 else sys.argv[1]
s = open(p).read()
if "YAMA24" in s:
    print("zaten uygulanmış"); sys.exit(0)
a = '''        log("BETRADAR eşleşme", k.get("mac"), "->", f"{m['ev']} - {m['dep']}", f"(bri {bri})")'''
b = '''        if iid not in _BR.setdefault("log", set()):   # YAMA24: bir kez
            _BR["log"].add(iid); log("BETRADAR eşleşme", k.get("mac"), "->", f"{m['ev']} - {m['dep']}", f"(bri {bri})")'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w").write(s)
print("YAMA24 OK")
