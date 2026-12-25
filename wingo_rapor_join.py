#!/usr/bin/env python3
# Wingo rapor: sonuc sayilari dogru cekilisten gelsin (round tekrar ediyor -> global_round ile esle)
import shutil, subprocess, sys
F = "/root/wingo-oracle/scraper.js"
s = open(F, encoding="utf-8").read()
yeni = "LEFT JOIN draws d ON d.global_round=p.global_round"
if yeni in s:
    print("zaten kurulu"); sys.exit(0)
eski = "LEFT JOIN draws d ON p.round=d.round"
n = s.count(eski)
assert n >= 1, "JOIN bulunamadi"
shutil.copy(F, "/root/scraper.yedek_join")
s = s.replace(eski, yeni)
open(F, "w", encoding="utf-8").write(s)
r = subprocess.run(["node", "--check", F], capture_output=True, text=True)
if r.returncode != 0:
    shutil.copy("/root/scraper.yedek_join", F)
    print("HATA, geri alindi:", r.stderr[:300]); sys.exit(1)
print("KURULDU (%d yer, yedek /root/scraper.yedek_join)" % n)
