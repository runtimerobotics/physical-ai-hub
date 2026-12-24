(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const a = (href, text) => {
    const link = el('a', text);
    if (/^https:\/\//i.test(href) || /^(hardware-|compare-)[a-z0-9-]+\.html$/.test(href)) link.href = href;
    if (link.origin !== location.origin) { link.rel = 'noopener noreferrer'; link.target = '_blank'; }
    return link;
  };
  const productLink = r => a('hardware-'+r.id+'.html', r.name);
  const sources = r => {
    const out = el('div', undefined, 'component-links');
    for (const l of r.links || []) out.append(a(l.url,l.label));
    return out;
  };
  async function get(file, key) {
    const response = await fetch('data/'+file+'.json');
    if (!response.ok) throw Error('Catalogue unavailable');
    const data=await response.json();
    if (!Array.isArray(data[key])) throw Error('Invalid catalogue');
    return data[key];
  }
  const label = (text,input) => {const l=el('label',text);l.append(input);return l;};
  const button = (text, fn) => {const b=el('button',text,'ghost');b.type='button';b.addEventListener('click',fn);return b;};
  const searchText = r => [r.name,r.maker,r.category,r.summary,...(r.specs||[]).map(s=>s.label+' '+s.value)].join(' ').toLowerCase();
  function fill(select, rows, current, disabled=new Set()) {
    select.replaceChildren(new Option('Choose a product',''));
    for(const r of rows) {const opt=new Option(r.name+' · '+r.maker,r.id);opt.disabled=disabled.has(r.id)&&r.id!==current;select.add(opt);}
    select.value=current;
  }
  const sorted = rows => [...rows].sort((a,b)=>a.name.localeCompare(b.name));
  async function compare() {
    const box=$('component-compare');if(!box)return;
    const status=$('component-status'), controls=$('component-controls'), out=$('component-output');
    try {
      const rows=sorted(await get(box.dataset.file,'products')), byId=new Map(rows.map(r=>[r.id,r]));
      const q=el('input');q.type='search';q.placeholder='Search names, makers and specifications';controls.append(label('Filter choices',q));
      const selects=Array.from({length:4},(_,i)=>{const s=el('select');s.id='component-slot-'+i;controls.append(label('Product '+(i+1),s));return s;});
      controls.append(button('Clear all',()=>{q.value='';choices([]);render();selects[0].focus();}));
      const values=()=>selects.map(s=>s.value);
      function choices(ids) {
        const words=q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
        for(let i=0;i<selects.length;i++){
          const current=ids[i]||'';
          fill(selects[i],rows.filter(r=>r.id===current||words.every(w=>searchText(r).includes(w))),current,new Set(ids));
        }
      }
      function render(update=true) {
        const selected=[...new Set(values().filter(v=>byId.has(v)))].map(v=>byId.get(v));
        status.textContent=selected.length+' selected · '+rows.length+' products'+(selected.length<2?' · Choose two or more to compare.':'');
        if(update){const url=new URL(location.href);url.searchParams.delete('item');selected.forEach(r=>url.searchParams.append('item',r.id));history.replaceState(null,'',url);}
        out.replaceChildren();if(!selected.length)return;
        const wrap=el('div',undefined,'insight-scroll');wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Side-by-side product comparison');
        const table=el('table',undefined,'insight-table insight-compare'), head=el('thead'), hr=el('tr'), attr=el('th','Specification');attr.scope='col';hr.append(attr);
        selected.forEach(r=>{const th=el('th');th.scope='col';th.append(productLink(r));hr.append(th);});head.append(hr);table.append(head);
        const body=el('tbody');
        const row=(name,fn)=>{const tr=el('tr'),th=el('th',name);th.scope='row';tr.append(th);selected.forEach(r=>{const td=el('td');td.append(fn(r));tr.append(td);});body.append(tr);};
        ['maker','category','summary','checked'].forEach((k,i)=>row(['Manufacturer','Category','Description','Sources checked'][i],r=>el('span',r[k]||'Not recorded')));
        const labels=[...new Set(selected.flatMap(r=>r.specs.map(s=>s.label)))].sort((a,b)=>a.localeCompare(b));
        labels.forEach(name=>row(name,r=>{const div=el('div');const matches=r.specs.filter(s=>s.label===name);if(!matches.length)return el('span','Not recorded','hint');matches.forEach(s=>{const p=el('p',s.value+' ');p.append(a(s.url,'Source ↗'));div.append(p);});return div;}));
        row('Official resources',sources);table.append(body);wrap.append(table);out.append(wrap);
        if(new Set(selected.map(r=>r.category)).size>1)out.append(el('p','Different product categories: these specifications may not be directly comparable.','hint'));
      }
      selects.forEach(s=>s.addEventListener('change',()=>{choices(values());render();}));q.addEventListener('input',()=>choices(values()));
      choices([...new Set(new URLSearchParams(location.search).getAll('item'))].filter(v=>byId.has(v)).slice(0,4));controls.hidden=false;render(false);
    }catch{status.textContent='Catalogue unavailable. Please retry or visit the product directory.';}
  }
  const groups=[['compute','hardware','products','Compute & control'],['sensors','sensors','products','Perception'],['actuators','actuators','products','Motion'],['software','learn','items','Software']];
  const common=['Check manufacturer voltage, current, peak loads and power budget; never infer electrical compatibility.','Verify communication protocols, connectors, drivers, firmware and supported operating systems.','Confirm mounting dimensions, mass, thermal limits and mechanical loads.','Plan emergency stop, safe state, guarding and supervised tests with a qualified engineer.'];
  const platformChecks={
    'Mobile robot':['Verify payload, wheel torque, braking, localization and battery reserve.'],
    'Manipulator':['Verify payload, reach, joint limits, rated continuous torque and collision handling.'],
    'Humanoid':['Verify joint limits, continuous torque, balance control, sensing and fall protection.'],
    'Quadruped':['Verify joint torque, leg geometry, terrain sensing, thermal margin and fall protection.'],
    'Custom platform':['Define operating envelope, payload, motion limits and acceptance tests.']
  };
  async function stack(){
    if(!$('stack-builder'))return;
    const status=$('stack-status'), platform=$('stack-platform'), currency=$('stack-currency'), flow=$('stack-flow'), bom=$('stack-bom'), total=$('stack-total');
    let items=[];const catalog=new Map(), pickers=new Map(), query=new URLSearchParams(location.search);
    try {
      const all=await Promise.all(groups.map(async([group,file,key])=>[group,await get(file,key)]));
      for(let [group,rows] of all){
        if(group==='software')rows=rows.filter(r=>r.category==='framework').map(r=>({id:r.url,name:r.title,maker:r.by,summary:r.summary,category:'Framework',links:[{label:'Official resource',url:r.url}],specs:[]}));
        catalog.set(group,new Map(sorted(rows).map(r=>[r.id,r])));
      }
      for(const [group,,,title] of groups){
        const section=el('section',undefined,'stack-picker');section.append(el('h3',title));
        const select=el('select');select.id='stack-add-'+group;
        const rows=[...catalog.get(group).values()];fill(select,rows,'');
        const addButton=button('Add',()=>{if(select.value)add(group,select.value);select.value='';});
        section.append(label('Choose '+title.toLowerCase(),select),addButton);$('stack-pickers').append(section);pickers.set(group,select);
      }
      function add(group,id,renderNow=true){
        const r=catalog.get(group)?.get(id);if(!r)return;
        const existing=items.find(x=>x.group===group&&x.id===id);
        if(existing){existing.qty=Math.min(999,existing.qty+1);}else items.push({group,id,r,qty:1,price:''});
        if(renderNow)render();
      }
      function calculate(){
        let n=0,missing=0;
        items.filter(x=>x.group!=='software').forEach(x=>{if(x.price===''||!Number.isFinite(Number(x.price))||Number(x.price)<0)missing++;else n+=x.qty*Number(x.price);});
        const hardware=items.filter(x=>x.group!=='software').length;
        total.textContent=!hardware?'No hardware selected.':(missing?'Partial quoted subtotal: ':'Quoted parts total: ')+new Intl.NumberFormat(undefined,{style:'currency',currency:currency.value}).format(n)+(missing?' · '+missing+' unpriced line(s).':'')+' · Excludes software, tax, shipping and other parts.';
      }
      function drawFlow(){
        flow.replaceChildren();
        for(const [group,,,title] of groups){
          const section=el('div',undefined,'stack-node');section.append(el('h3',title));const list=items.filter(x=>x.group===group);if(list.length)list.forEach(x=>section.append(el('p',x.r.name+' × '+x.qty)));else section.append(el('p','Not selected','hint'));flow.append(section);
        }
      }
      function render(){
        status.textContent=items.length+' selected line(s) · Compatibility not verified';
        bom.replaceChildren();drawFlow();
        if(!items.length)bom.append(el('p','Add parts above to build your list.','hint'));
        for(const x of items){
          const card=el('article',undefined,'stack-bom-row'),info=el('div');info.append(el('p',x.r.category+' · '+x.r.maker,'directory-meta'));
          const h=el('h3');h.append(x.group==='software'?a(x.r.id,x.r.name):productLink(x.r));info.append(h,el('p',x.r.summary),sources(x.r));
          const prices=x.r.specs.filter(s=>/price|pricing/i.test(s.label));
          prices.forEach(s=>{const p=el('p',s.label+': '+s.value+' ');p.append(a(s.url,'Source ↗'));info.append(p);});
          card.append(info);const actions=el('div',undefined,'stack-row-controls');
          const qty=el('input');qty.type='number';qty.min=1;qty.max=999;qty.step=1;qty.value=x.qty;
          qty.addEventListener('change',()=>{qty.value=x.qty=Math.max(1,Math.min(999,Math.floor(Number(qty.value)||1)));drawFlow();calculate();});actions.append(label('Quantity',qty));
          if(x.group!=='software'){const price=el('input');price.type='number';price.min=0;price.step='any';price.placeholder='Optional';price.value=x.price;price.addEventListener('input',()=>{x.price=price.value;calculate();});actions.append(label('Unit quote ('+currency.value+')',price));}
          const remove=button('Remove',()=>{
            const place=items.indexOf(x);items=items.filter(y=>y!==x);render();
            (bom.querySelectorAll('.stack-remove')[Math.min(place,items.length-1)]||pickers.get(x.group)).focus();
          });remove.classList.add('stack-remove');remove.setAttribute('aria-label','Remove '+x.r.name);actions.append(remove);card.append(actions);bom.append(card);
        }
        calculate();const check=$('stack-checklist');check.replaceChildren();const ul=el('ul');[...common,...(platformChecks[platform.value]||[])].forEach(t=>ul.append(el('li',t)));check.append(ul);
      }
      currency.addEventListener('change',()=>{items.forEach(x=>x.price='');render();status.textContent+=' · Quotes cleared when currency changed';});platform.addEventListener('change',render);
      $('stack-reset').addEventListener('click',()=>{items=[];render();});
      $('stack-export').addEventListener('click',()=>{
        const csv=v=>'"'+String(v??'').replace(/^[=+\-@]/,"'$&").replace(/"/g,'""')+'"';
        const rows=[['Platform','Group','Product','Quantity','Quote currency','Unit quote','Source','Compatibility'],...items.map(x=>[platform.value,x.group,x.r.name,x.qty,currency.value,x.price,x.r.links[0]?.url||'','Not verified'])];
        const url=URL.createObjectURL(new Blob([rows.map(r=>r.map(csv).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
        const link=el('a');link.href=url;link.download='physical-ai-stack.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
      });
      for(const [group] of groups)for(const id of query.getAll(group).slice(0,10))add(group,id,false);
      $('stack-controls').hidden=false;render();
    }catch{status.textContent='One or more catalogues could not be loaded. Please retry.';}
  }
  compare();stack();
})();
