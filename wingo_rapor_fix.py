#!/usr/bin/env python3
# Wingo rapor kartlari: x/6 ve X carpanini her zaman gercek 35 sayidan hesapla
import re, shutil, subprocess, sys
F = "/root/wingo-oracle/scraper.js"
s = open(F, encoding="utf-8").read()
if "RAPOR_FIX35" in s:
    print("zaten kurulu"); sys.exit(0)
o = s

# 1) rapor: actual_all 35 sayiyla sinirla
a = "var aAll = r.actual_all    ? r.actual_all.split(',').map(Number)    : [];"
assert s.count(a) == 1, "aAll satiri bulunamadi"
s = s.replace(a, a + " if (aAll.length > 35) aAll = aAll.slice(0, 35); // RAPOR_FIX35")

# 2) A karti: canli hesap
b = "if (pc6.length > 0 || c6m !== '-') {"
assert s.count(b) == 1, "A blogu bulunamadi"
s = s.replace(b, "if (aAll.length > 0 && pc6.length > 0) c6m = aAll.filter(function(n){ return pc6.indexOf(n) !== -1; }).length;\n        " + b)

# 3) B-E kartlari: once canli hesap, yoksa DB
for x in "bcde":
    eski = ("var c6%sm2 = c6%sm2raw >= 0 ? c6%sm2raw : (aAll.length > 0 && pc6%s2.length > 0 ? "
            "aAll.filter(function(n){ return pc6%s2.indexOf(n) !== -1; }).length : '-');") % ((x,) * 5)
    assert s.count(eski) == 1, "6-%s satiri bulunamadi" % x.upper()
    yeni = ("var c6%sm2 = (aAll.length > 0 && pc6%s2.length > 0) ? "
            "aAll.filter(function(n){ return pc6%s2.indexOf(n) !== -1; }).length : (c6%sm2raw >= 0 ? c6%sm2raw : '-');") % ((x,) * 5)
    s = s.replace(eski, yeni)

shutil.copy(F, "/root/scraper.yedek_rapor")
open(F, "w", encoding="utf-8").write(s)
r = subprocess.run(["node", "--check", F], capture_output=True, text=True)
if r.returncode != 0:
    shutil.copy("/root/scraper.yedek_rapor", F)
    print("HATA, geri alindi:", r.stderr[:300]); sys.exit(1)
print("KURULDU (yedek /root/scraper.yedek_rapor)")
