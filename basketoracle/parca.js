/* bk-piyasa-yama5 : MODEL ↔ PİYASA (paralel + mix) */
const PZ_MIX = 0.5;                       // mix = %50 model + %50 piyasa
const _pzStore = {};
function pzCdf(z){                         // standart normal
  const t=1/(1+0.2316419*Math.abs(z)), d=0.3989423*Math.exp(-z*z/2);
  const p=d*t*(0.3193815+t*(-0.3565638+t*(1.781478+t*(-1.821256+t*1.330274))));
  return z>0?1-p:p;
}
function pzStd(a){                         // modelin fark sapması: kendi handikap yüzdelerinden geri bulunur
  let en=null;
  (a.handicap_lines||[]).forEach(l=>{
    const p=l.p_home_cover/100, u=Math.abs(p-0.5);
    if(p>0.02 && p<0.98 && u>0.05 && (!en || u>en.u)) en={u:u,p:p,T:l.line};
  });
  if(!en) return null;
  let lo=-4, hi=4;
  for(let i=0;i<40;i++){ const m=(lo+hi)/2; if(pzCdf(m)<en.p) lo=m; else hi=m; }
  const sd=((a.spread||0)-en.T)/lo;
  return sd>0?sd:null;
}
const pzIs = v => (v>0?'+':'')+String(v).replace('.',',');
const pzN  = v => v==null?'–':String(Math.round(v*10)/10).replace('.',',');
const pzO  = v => v?Number(v).toFixed(2):'–';
const pzE  = s => String(s==null?'':s).replace(/[&<>"]/g, c => '&#'+c.charCodeAt(0)+';');
function pzKisa(ad){ const w=String(ad||'').trim().split(/\s+/); return w.slice(0, (w[0]||'').length<4?2:1).join(' '); }

function pzMerdiven(baslik, sol, sag, satirlar, sirket, not){
  const hucre = (v,r) => `<div class="pz-c" style="color:${r}">${v==null?'–':'%'+Math.round(v)}</div>`;
  let h = `<div class="section-title">${baslik}</div><div class="pz-kutu">
    <div class="pz-s pz-bas"><div>${pzE(sol)}</div><div class="pz-c" style="color:var(--blue)">Model</div><div class="pz-c" style="color:var(--yellow)">Piyasa</div><div class="pz-c" style="color:var(--purple)">Mix</div><div class="pz-r">${sirket?pzE(sirket):''}</div></div>`;
  satirlar.forEach(s=>{
    const mix = s.m!=null && s.p!=null ? PZ_MIX*s.m+(1-PZ_MIX)*s.p : null;
    const cub = (v,r) => v==null?'':`<div class="pz-cub"><i style="width:${v}%;background:${r}"></i></div>`;
    h += `<div class="pz-s${s.ana?' pz-ana':''}">
      <div class="pz-et">${s.et}</div>${hucre(s.m,'var(--blue)')}${hucre(s.p,'var(--yellow)')}${hucre(mix,'var(--purple)')}
      <div class="pz-r">${s.o1||s.o2?`${pzO(s.o1)} <span>/</span> ${pzO(s.o2)}`:'–'}</div>
      <div class="pz-cubuk">${cub(s.m,'var(--blue)')}${cub(s.p,'var(--yellow)')}${cub(mix,'var(--purple)')}</div>
    </div>`;
  });
  return h + `</div><div class="pz-not">${not}</div>`;
}

function pzCiz(mid, a, d){
  const m=_matchStore[mid]||{}, ev=pzKisa(m.home_team)||'Ev', dep=pzKisa(m.away_team)||'Dep';
  const sd=pzStd(a), sp=a.spread||0, var_=d&&d.var;
  const pH = h => sd ? 100*pzCdf((sp+h)/sd) : null;                       // ev h handikabını kapatır
  const pU = L => a.std_total ? 100*(1-pzCdf((L-a.exp_total)/a.std_total)) : null;
  let html='';

  if(var_){
    const id=d.iddaa||{}, ah=d.ah||{}, ou=d.ou||{}, sah=ah.sirket, sou=ou.sirket, s=pzE(d.sirket);
    const sat=(ad,x)=>`<div class="pz-o"><div>${ad}</div>${x.map((v,i)=>`<div class="pz-c" style="color:${['var(--blue)','var(--text)','var(--yellow)','var(--orange)'][i]}">${v}</div>`).join('')}</div>`;
    const alt=(b,k)=>`<b>${b}</b>${k?`<small>${k}</small>`:''}`;
    const ms=d.ms||{};
    html+=`<div class="section-title">MODEL ↔ PİYASA</div><div class="pz-kutu">
      <div class="pz-o pz-bas"><div></div><div class="pz-c" style="color:var(--blue)">Model</div><div class="pz-c">${s}</div><div class="pz-c" style="color:var(--yellow)">${d.buro} büro</div><div class="pz-c" style="color:var(--orange)">iddaa</div></div>
      ${sat('Kazanan<small>'+pzE(ev)+'</small>',[alt('%'+Math.round(a.prob_home)),alt(pzO(ms.o1),pzO(ms.o2)),alt(ms.p!=null?'%'+Math.round(ms.p):'–'),alt('–')])}
      ${sat('Handikap<small>'+pzE(ev)+'</small>',[alt(pzIs(Math.round(-sp*10)/10)),sah?alt(pzIs(sah.cizgi),pzO(sah.o1)+' / '+pzO(sah.o2)):alt('–'),ah.gercek!=null?alt(pzIs(ah.gercek)):alt('–'),id.ah?alt(pzIs(id.ah.cizgi),pzO(id.ah.o1)+' / '+pzO(id.ah.o2)):alt('–')])}
      ${sat('Toplam<small>Üst / Alt</small>',[alt(pzN(a.exp_total)),sou?alt(pzN(sou.cizgi),pzO(sou.o1)+' / '+pzO(sou.o2)):alt('–'),ou.gercek!=null?alt(pzN(ou.gercek)):alt('–'),id.ou?alt(pzN(id.ou.cizgi),pzO(id.ou.o1)+' / '+pzO(id.ou.o2)):alt('–')])}
    </div><div class="pz-not">${pzE(d.durum)} · ${d.t?new Date(d.t*1000).toLocaleTimeString('tr-TR',{timeZone:'Europe/Istanbul',hour:'2-digit',minute:'2-digit'}):''}</div>`;
  }

  // handikap merdiveni: aynı çizgide model + piyasa + mix
  let H = var_ && d.ah ? d.ah.satir.map(x=>({h:x.h,p:x.p,o1:x.o1,o2:x.o2,ana:x.h===d.ah.ana})) : [];
  if(!H.length && sd){ const o=Math.round(-sp-0.5)+0.5; H=[-6,-4,-2,0,2,4,6].map(k=>({h:o+k,ana:k===0})); }
  if(H.length && sd!=null) html+=pzMerdiven('HANDİKAP', ev+' / '+dep, '', H.map(x=>({
      et:`<b>${pzIs(x.h)}</b> <span>/ ${pzIs(-x.h)}</span>`, m:pH(x.h), p:x.p, o1:x.o1, o2:x.o2, ana:x.ana})),
      var_&&d.sirket, `Yüzde: ${pzE(ev)} o handikabı kapatır. Örnek: −5,5 = 6+ farkla kazanır.`);

  if(var_ && d.ou && a.std_total) html+=pzMerdiven('TOPLAM SAYI','Üst / Alt','',d.ou.satir.map(x=>({
      et:`<b>${pzN(x.h)}</b>`, m:pU(x.h), p:x.p, o1:x.o1, o2:x.o2, ana:x.h===d.ou.ana})), d.sirket, 'Yüzde: Üst gelir. Mix = %50 model + %50 piyasa.');

  if(!d) html+='<div class="pz-not">Piyasa oranları yükleniyor…</div>';
  else if(!var_) html+=`<div class="pz-not">Piyasa: ${pzE(d.neden||'alınamadı')}</div>`;
  return html;
}

async function pzYukle(mid, a){
  const yaz = d => { const k=document.getElementById('pz-'+mid); if(k) k.innerHTML=pzCiz(mid,a,d); };
  const e=_pzStore[mid];
  if(e && Date.now()-e.t<120000){ yaz(e.d); return; }
  yaz(null);
  let d;
  try{
    const m=_matchStore[mid]||{};
    const q=new URLSearchParams({ev:m.home_team||'',dep:m.away_team||'',ko:m.timestamp||0});
    d=await (await fetch('/api/piyasa/'+mid+'?'+q)).json();
    _pzStore[mid]={t:Date.now(),d:d};
  }catch(x){ d={var:false,neden:'bağlantı hatası'}; }
  yaz(d);
}

