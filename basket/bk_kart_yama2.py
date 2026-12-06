"""BasketOracle kart: 1xBet ↔ Model karşılaştırma tablosu (Handikap / Alt-Üst / İY Alt-Üst).
Yama-1'in sıkışık handikap satırını kaldırır, MAÇ SONUCU altına tek bir düzenli tablo ekler. Diğer bölümler aynı.
Kullanım: python3 bk_kart_yama2.py /root/sofa-proxy/templates/index.html   (parça bulunamazsa hiçbir şey değişmez)"""
import re
import shutil
import sys
import time

p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "bk1xbet-tablo" in s:
    print("zaten uygulanmış")
    sys.exit(0)

# 1) yama-1 handikap satırını kaldır
m = re.search(r"    if\(a\.mkt_spread_line != null\)\{\n      const L = a\.mkt_spread_line, T = -L;.*?\n    \}\n(    hcapHtml\+='</div>';)", s, re.S)
if not m:
    print("DEĞİŞİKLİK YAPILMADI: yama-1 handikap satırı bulunamadı")
    sys.exit(1)
s = s[:m.start()] + m.group(1) + s[m.end():]

# 2) tablo
TABLO = r"""  /* bk1xbet-tablo */
  let xbHtml = '';
  {
    const f2 = v => v ? Number(v).toFixed(2) : '–';
    const sg = v => (v>0?'+':'') + v;
    const deger = (p, o) => (p!=null && o) ? Math.round((p*o-1)*1000)/10 : null;
    const hukum = (ad1, e1, ad2, e2) => {
      const b = (e1!=null && (e2==null || e1>=e2)) ? [ad1,e1] : [ad2,e2];
      return (b[1]!=null && b[1]>0)
        ? `<span style="color:var(--green);font-weight:800">${b[0]} +${b[1]}%</span>`
        : `<span style="color:var(--muted)">yok</span>`;
    };
    const satir = (pazar, barem, oran, model, h) => `
      <div style="display:grid;grid-template-columns:1.05fr 1.15fr 1.2fr .85fr;gap:6px;align-items:center;padding:7px 8px;border-top:1px solid #30363d">
        <div><div style="font-size:.6rem;color:var(--muted)">${pazar}</div><div style="font-size:.85rem;font-weight:800;color:var(--yellow)">${barem}</div></div>
        <div style="font-size:.68rem;line-height:1.35">${oran}</div>
        <div style="font-size:.68rem;line-height:1.35;color:var(--blue)">${model}</div>
        <div style="font-size:.7rem;text-align:right">${h}</div>
      </div>`;
    let rows = '';
    if(a.mkt_spread_line != null){
      const L = a.mkt_spread_line, T = -L;
      const hl = (a.handicap_lines||[]).slice().sort((x,y)=>x.line-y.line);
      let pm = null;
      for(let i=0;i<hl.length-1;i++){
        if(T>=hl[i].line && T<=hl[i+1].line){
          const f=(T-hl[i].line)/((hl[i+1].line-hl[i].line)||1);
          pm=(hl[i].p_home_cover+f*(hl[i+1].p_home_cover-hl[i].p_home_cover))/100; break;
        }
      }
      const mh = a.spread!=null ? sg(Math.round(-a.spread*10)/10) : '–';
      rows += satir('Handikap Ev', sg(L),
        `Ev <b>${f2(a.mkt_spread_home)}</b><br>Dep <b>${f2(a.mkt_spread_away)}</b>`,
        `Ev ${mh}${pm!=null?`<br>Ev kapatır %${Math.round(pm*100)}`:''}`,
        pm!=null ? hukum('Ev', deger(pm, a.mkt_spread_home), 'Dep', deger(1-pm, a.mkt_spread_away)) : '');
    }
    const ou = (lines, L) => (lines||[]).find(l => l.line == L);
    if(a.mkt_ou_line != null){
      const r = ou(a.ou_lines, a.mkt_ou_line), po = r ? r.p_over/100 : null;
      rows += satir('Alt / Üst', a.mkt_ou_line,
        `Ü <b>${f2(a.mkt_ou_over)}</b><br>A <b>${f2(a.mkt_ou_under)}</b>`,
        `${a.exp_total ?? '–'}${po!=null?`<br>Üst %${Math.round(po*100)}`:''}`,
        po!=null ? hukum('Üst', deger(po, a.mkt_ou_over), 'Alt', deger(1-po, a.mkt_ou_under)) : '');
    }
    if(a.mkt_iy_line != null){
      const r = ou(a.iy_ou_lines, a.mkt_iy_line), po = r ? r.p_over/100 : null;
      rows += satir('İY Alt / Üst', a.mkt_iy_line,
        `Ü <b>${f2(a.mkt_iy_over)}</b><br>A <b>${f2(a.mkt_iy_under)}</b>`,
        `${a.exp_iy_total ? Math.round(a.exp_iy_total*10)/10 : '–'}${po!=null?`<br>Üst %${Math.round(po*100)}`:''}`,
        po!=null ? hukum('Üst', deger(po, a.mkt_iy_over), 'Alt', deger(1-po, a.mkt_iy_under)) : '');
    }
    if(rows){
      xbHtml = `<div class="section-title">1XBET ↔ MODEL</div>
      <div style="background:var(--card2);border:1px solid #e3b34155;border-radius:8px;overflow:hidden;margin-bottom:8px">
        <div style="display:grid;grid-template-columns:1.05fr 1.15fr 1.2fr .85fr;gap:6px;padding:5px 8px;font-size:.58rem;color:var(--muted);letter-spacing:.04em">
          <div>PAZAR · BAREM</div><div>1XBET ORAN</div><div>MODEL</div><div style="text-align:right">DEĞER</div>
        </div>${rows}
      </div>`;
    }
  }

"""
A = "  panel.innerHTML = sysPredHtml + valueAlertHtml + statRow + resultGrid + implHtml + hcapHtml"
if s.count(A) != 1:
    print("DEĞİŞİKLİK YAPILMADI: panel.innerHTML satırı bulunamadı")
    sys.exit(1)
s = s.replace(A, TABLO + A.replace("implHtml + hcapHtml", "implHtml + xbHtml + hcapHtml"))

yedek = p + time.strftime(".bak_%m%d%H%M")
shutil.copy(p, yedek)
open(p, "w", encoding="utf-8").write(s)
print("tamam, yedek:", yedek)
