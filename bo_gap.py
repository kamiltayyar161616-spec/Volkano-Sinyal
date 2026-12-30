"""BasketOracle GAP düzeltmesi (30.12 kullanıcı: "Düzelt ... alt için olanını da yapabilir misin").
- Bahisçi toplam çizgisi olmayan maç GAP sayılmaz (sistemin kendi en düşük çizgisi bahisçi çizgisi sanılıyordu). Raporda da aynı düzeltme (maç + ilk yarı).
- GAP ikiye ayrıldı: GAP ÜST (sistem, çizgiden en az 8 yüksek) ve GAP ALT (en az 8 düşük). Kartta fark yazısı. Raporda GAP ALT başarısı.
Model ve sınırlar (filtre 8, rapor 4 ve 2) değişmez."""
import os, shutil, subprocess, sys, time, urllib.request
F = os.environ.get("F", "/root/sofa-proxy/templates/index.html"); Y = os.environ.get("Y", "/root/bo_index.yedek_gap"); s = open(F, encoding="utf-8").read()
if "btn-gapalt" in s: sys.exit("zaten kurulu")
D = [(2, "analysis ? (analysis.ou_lines || []) : []", "(analysis && analysis.mkt_ou_line != null) ? (analysis.ou_lines || []) : []"),
 (2, "analysis ? (analysis.iy_ou_lines || []) : []", "(analysis && analysis.mkt_iy_line != null) ? (analysis.iy_ou_lines || []) : []"),
 (1, """onclick="setFilter('gap')">🎯 GAP</button>""", """onclick="setFilter('gap')">⬆ GAP ÜST</button>\n  <button class="filter-btn" id="btn-gapalt" onclick="setFilter('gapalt')">⬇ GAP ALT</button>"""),
 (1, "  .filter-btn#btn-iy.active{", "  .filter-btn#btn-gapalt.active{background:#58a6ff;color:#000;border-color:#58a6ff}\n  .filter-bar{gap:5px} .filter-btn{white-space:nowrap}\n  .gap-tag{display:block;font-size:.58rem;font-weight:700;margin-top:3px;white-space:nowrap} .gap-tag.ust{color:#e3b341} .gap-tag.alt{color:#58a6ff}\n  .filter-btn#btn-iy.active{"),
 (1, "['all','conf','gap','iy'].forEach", "['all','conf','gap','gapalt','iy'].forEach"),
 (1, """      if(!a || !a.ou_lines || !a.ou_lines.length) { show = false; }
      else {
        const ouLine = a.ou_lines[0];
        const gap = (a.exp_total && ouLine.line) ? a.exp_total - ouLine.line : 0;
        show = gap >= 8;
      }
""", """      show = _gapFark(a) >= 8;
    } else if(show && _currentFilter === 'gapalt'){
      show = _gapFark(a) <= -8;
"""),
 (1, "_currentFilter === 'gap' ? 'GAP sinyali'", "_currentFilter === 'gap' ? 'GAP ÜST sinyali'\n    : _currentFilter === 'gapalt' ? 'GAP ALT sinyali'"),
 (1, "function _updateCardBadge(mid){", "// sistem toplamı - bahisçi çizgisi; bahisçi çizgisi yoksa 0 (sinyal yok)\nfunction _gapFark(a){ return (a && a.exp_total && a.mkt_ou_line) ? a.exp_total - a.mkt_ou_line : 0; }\n\nfunction _updateCardBadge(mid){"),
 (1, "    badge.textContent = a.confidence + '%';\n", """    badge.textContent = a.confidence + '%';
    const g = _gapFark(a), et = document.getElementById(`gap-${mid}`);
    if(et){ et.className = 'gap-tag ' + (g > 0 ? 'ust' : 'alt'); et.textContent = Math.abs(g) >= 8 ? (g > 0 ? 'ÜST +' : 'ALT −') + Math.abs(g).toFixed(1) : ''; }
"""),
 (1, """id="badge-${m.match_id}">…</span>""", """id="badge-${m.match_id}">…</span>\n        <span id="gap-${m.match_id}"></span>"""),
 (1, "  const gapUstPct = gapUst.length > 0 ? Math.round(gapUstWin/gapUst.length*100) : null;\n", """  const gapUstPct = gapUst.length > 0 ? Math.round(gapUstWin/gapUst.length*100) : null;
  const gapAlt = reportMatches.filter(m => m.gap_dir === 'alt' && ['win','loss'].includes(m.gap_result));
  const gapAltWin = gapAlt.filter(m => m.gap_result === 'win').length;
  const gapAltPct = gapAlt.length > 0 ? Math.round(gapAltWin/gapAlt.length*100) : null;
"""),
 (1, """${gapUstPct!==null?gapUstPct+'%':'–%'}</span></div>
    </div>
""", """${gapUstPct!==null?gapUstPct+'%':'–%'}</span></div>
    </div>
    <div class="report-section">
      <div class="report-section-title">🎯 GAP Sinyali Başarısı (ALT)</div>
      <div class="report-kv"><span class="rk">Sinyal verilen</span><span class="rv">${gapAlt.length}</span></div>
      <div class="report-kv"><span class="rk">Doğru</span><span class="rv">${gapAltWin} / ${gapAlt.length}</span></div>
      <div class="report-kv"><span class="rk">Başarı oranı</span><span class="rv ${pctColor(gapAltPct)}">${gapAltPct!==null?gapAltPct+'%':'–%'}</span></div>
    </div>
""")]
for n, a, b in D:
    if s.count(a) != n: sys.exit(f"DUR: sayfa beklediğim gibi değil, hiçbir şey değişmedi ({s.count(a)} kez, {n} olmalı: {a.strip()[:60]!r})")
    s = s.replace(a, b)
shutil.copy2(F, Y); open(F, "w", encoding="utf-8").write(s)
if "deneme" in sys.argv: sys.exit("deneme tamam")
subprocess.run(["systemctl", "restart", "sofa-proxy"]); print("kuruldu, sayfa açılıyor...", flush=True); ok, h = False, ""
for _ in range(9):
    time.sleep(5)
    try: ok = "btn-gapalt" in urllib.request.urlopen("http://127.0.0.1:5002/", timeout=15).read().decode()
    except Exception as e: h = str(e)[:80]
    if ok: break
if not ok: shutil.copy2(Y, F); subprocess.run(["systemctl", "restart", "sofa-proxy"]); sys.exit(f"SORUN: eski sayfaya dönüldü ({h})")
print("TAMAM · yedek", Y)
