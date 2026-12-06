"""BasketOracle maç kartına 1xBet satırları (handikap, A/Ü, İY A/Ü) — kart yapısı değişmez, sadece sarı satır eklenir.
Kullanım: python3 bk_kart_yama.py /root/sofa-proxy/templates/index.html
Herhangi bir parça bulunamazsa HİÇBİR değişiklik yapmaz."""
import shutil
import sys
import time

p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "bk1xbet-yama" in s:
    print("zaten uygulanmış");
    sys.exit(0)

D = [
    # A/Ü: 1xBet baremi varsa her zaman sarı satır (eski: sadece model farkı ≥0.5 ise)
    ("""  const ouSource = b365 || (sofaOuLine && sofaOuDiff >= 0.5""",
     """  /* bk1xbet-yama */
  const ouSource = b365 || (a.mkt_ou_line != null ? {ou_line: a.mkt_ou_line, ou_over: a.mkt_ou_over, ou_under: a.mkt_ou_under} : null) || (sofaOuLine && sofaOuDiff >= 0.5"""),
    ("""  const iySource = b365 || (sofaIyLine && sofaIyDiff >= 0.5""",
     """  const iySource = b365 || (a.mkt_iy_line != null ? {iy_line: a.mkt_iy_line, iy_over: a.mkt_iy_over, iy_under: a.mkt_iy_under} : null) || (sofaIyLine && sofaIyDiff >= 0.5"""),
    ("""📊 Piyasa</span>""", """📊 1xBet</span>"""),
    # Handikap: 1xBet satırı + modelin o barem için ev kapama olasılığı
    ("""    hcapHtml+='</div>';
  }""",
     """    if(a.mkt_spread_line != null){
      const L = a.mkt_spread_line, T = -L;
      const hl = a.handicap_lines.slice().sort((x,y)=>x.line-y.line);
      let pm = null;
      for(let i=0;i<hl.length-1;i++){
        if(T>=hl[i].line && T<=hl[i+1].line){
          const f=(T-hl[i].line)/((hl[i+1].line-hl[i].line)||1);
          pm=Math.round((hl[i].p_home_cover+f*(hl[i+1].p_home_cover-hl[i].p_home_cover))*10)/10; break;
        }
      }
      const f2 = v => v ? Number(v).toFixed(2) : '–';
      const pmTxt = pm==null ? '' : `<span style="font-size:.65rem;margin-left:auto;color:${pm>=55?'var(--green)':pm<=45?'var(--red)':'var(--text)'}">Model Ev %${pm}</span>`;
      const mdl = a.spread!=null ? `<span style="font-size:.58rem;color:var(--blue);margin-left:4px">(model ${-a.spread>0?'+':''}${Math.round(-a.spread*10)/10})</span>` : '';
      hcapHtml+=`<div class="hcap-row" style="margin-top:3px">
        <div class="hcap-line" style="color:var(--yellow);font-size:.65rem">🟡${L>0?'+':''}${L}</div>
        <div style="flex:1;height:20px;border-radius:4px;background:var(--card2);border:1px solid #e3b34144;display:flex;align-items:center;padding:0 10px;gap:10px">
          <span style="font-size:.65rem;color:var(--yellow);font-weight:700">📊 1xBet Ev${mdl}</span>
          <span style="font-size:.65rem;color:var(--green)">Ev: ${f2(a.mkt_spread_home)}</span>
          <span style="font-size:.65rem;color:var(--red)">Dep: ${f2(a.mkt_spread_away)}</span>
          ${pmTxt}
        </div>
      </div>`;
    }
    hcapHtml+='</div>';
  }"""),
]
eksik = [a[:50] for a, _ in D if s.count(a) != 1]
if eksik:
    print("DEĞİŞİKLİK YAPILMADI, bulunamayan/çoklu parça:", eksik)
    sys.exit(1)
for a, b in D:
    s = s.replace(a, b)
yedek = p + time.strftime(".bak_%m%d%H%M")
shutil.copy(p, yedek)
open(p, "w", encoding="utf-8").write(s)
print("tamam, yedek:", yedek)
