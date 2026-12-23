(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const make = (tag, text) => {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    return el;
  };
  const safeLink = (url, text) => {
    if (!url || !/^https:\/\//i.test(url)) return make('span', 'Not recorded');
    const a = make('a', text + ' ↗');
    a.href = url;
    a.rel = 'noopener noreferrer';
    return a;
  };
  const pretty = s => String(s || 'Not recorded').replace(/-/g, ' ');
  const typeNames = {vla:'Vision-language-action (VLA)', vlm:'Vision-language & reasoning',policy:'Imitation-learning policy','world-model':'World model',perception:'Perception & 3D vision',navigation:'Navigation',arm:'Arm',bimanual:'Two-arm setup','mobile-manipulator':'Mobile manipulator',mobile:'Mobile robot',quadruped:'Quadruped',humanoid:'Humanoid',desktop:'Desktop robot'};
  const missing = 'Not recorded';
  const wordsMatch = (text,q) => q.toLowerCase().trim().split(/\s+/).every(w => text.toLowerCase().includes(w));

  async function comparison() {
    const box = $('comparison');
    if (!box) return;
    const kind = box.dataset.kind, robot = kind === 'robots';
    try {
      const res = await fetch('data/' + kind + '.json');
      if (!res.ok) throw Error('Unavailable');
      const data = await res.json();
      const records = data[kind];
      if (!Array.isArray(records)) throw Error('Invalid catalogue');
      const byName = new Map(records.map(r => [r.name,r]));
      const sorted = [...byName.keys()].sort((a,b) => a.localeCompare(b));
      const selectors = $('comparison-controls');
      const queryLabel = make('label','Filter available choices');
      const query = make('input'); query.type='search'; query.placeholder='Name, organization, type or software';
      queryLabel.append(query);
      const pickers = [];
      const requested = [...new Set(new URLSearchParams(location.search).getAll('item'))].filter(n=>byName.has(n)).slice(0,4);
      for (let i=0;i<4;i++) {
        const label = make('label', (robot?'Robot ':'Model ')+(i+1));
        const select = make('select');
        select.dataset.slot = String(i);
        label.append(select); pickers.push(select); selectors.append(label);
      }
      selectors.prepend(queryLabel);
      const reset = make('button','Clear all'); reset.type='button'; reset.className='ghost'; selectors.append(reset);
      function choices(values) {
        for (const [i,picker] of pickers.entries()) {
          const current=values[i]||'';
          picker.replaceChildren(new Option('Choose '+(robot?'a robot':'a model'),''));
          for(const name of sorted) {
            const r=byName.get(name);
            if(name!==current && !wordsMatch([name,r.org||r.maker,r.type,r.access,r.summary,r.price,(r.stack||[]).join(' ')].join(' '),query.value)) continue;
            const option=new Option(name,name);
            option.disabled = name!==current && values.includes(name);
            picker.add(option);
          }
          picker.value=current;
        }
      }
      const vals = () => pickers.map(p=>p.value);
      function render(updateUrl=true) {
        const rows=[...new Set(vals().filter(n=>byName.has(n)))].map(n=>byName.get(n));
        const output=$('comparison-output'); output.replaceChildren();
        $('comparison-status').textContent= rows.length+' selected · '+records.length+' in catalogue'+(data.checked?' · Collection checked '+data.checked:'')+(rows.length<2?' · Choose at least two to compare.':'');
        if(updateUrl) {
          const url=new URL(location.href); url.searchParams.delete('item');
          for(const r of rows) url.searchParams.append('item',r.name);
          history.replaceState(null,'',url);
        }
        if(!rows.length) return;
        const outer=make('div'); outer.className='insight-scroll'; outer.tabIndex=0;
        outer.setAttribute('role','region'); outer.setAttribute('aria-label','Side-by-side comparison');
        const table=make('table'); table.className='insight-table insight-compare';
        const thead=make('thead'), header=make('tr');
        header.append(make('th','Attribute'));
        for(const r of rows) {
          const th=make('th',r.name); th.scope='col';header.append(th);
        }
        thead.append(header);table.append(thead);
        const tbody=make('tbody');
        const text = x => make('span',x||missing);
        const links = pairs => {
          const node=make('div');
          for(const [u,t] of pairs) if(u) {node.append(safeLink(u,t),make('br'));}
          return node.childNodes.length?node:text(missing);
        };
        const image = r => {
          const container=make('div');container.className='comparison-image';
          if(r.image && (/^https:\/\//i.test(r.image)||/^assets\//.test(r.image))){
            const img=make('img');img.src=r.image;img.alt=r.name;img.loading='lazy';img.referrerPolicy='no-referrer';
            img.addEventListener('error',()=>{container.replaceChildren(text('Image unavailable'));});container.append(img);
          }else container.append(text('Image not recorded'));
          return container;
        };
        const fields=robot?[
          ['Photo',image],['Manufacturer',r=>text(r.maker)],['Type',r=>text(typeNames[r.type]||pretty(r.type))],
          ['Price band',r=>text(r.price||'Price not recorded')],['Applications',r=>text((r.use||[]).join(', '))],
          ['Software / stack',r=>text((r.stack||[]).join(', '))],['Catalogue description',r=>text(r.summary)],
          ['Payload, DoF, dimensions and sensors',()=>text('Not separately recorded; check description and manufacturer')],
          ['Sources',r=>links([[r.url,'Official robot page']])]
        ]:[
          ['Organization',r=>text(r.org)],['Type',r=>text(typeNames[r.type]||pretty(r.type))],
          ['Release year',r=>text(String(r.year||missing))],['Access',r=>text(r.access||'Not verified')],
          ['Parameters',r=>text(r.parameters)],['Licence / terms',r=>text(r.licence||'Not verified')],
          ['Capabilities',r=>text(r.summary)],['Hardware / supported robots',()=>text('Not separately recorded; check publication and repository')],
          ['Sources',r=>links([[r.paper,'Paper / announcement'],[r.code,'Code / weights'],[r.licence_url,'Licence / access terms'],[r.base_terms,'Base model terms']])]
        ];
        for(const [name,fn] of fields){
          const tr=make('tr'),th=make('th',name);th.scope='row';tr.append(th);
          for(const r of rows){const td=make('td');td.append(fn(r));tr.append(td);}
          tbody.append(tr);
        }
        table.append(tbody);outer.append(table);output.append(outer);
        const note=make('p',robot?'Prices are broad catalogue bands, not current quotes. Confirm availability and exact specifications with the manufacturer.':'Access labels reproduce recorded terms; check code, weights and base-model licences separately.');
        note.className='hint';output.append(note);
      }
      for(const picker of pickers)picker.addEventListener('change',()=>{choices(vals());render();});
      query.addEventListener('input',()=>choices(vals()));
      reset.addEventListener('click',()=>{query.value='';choices([]);render();pickers[0].focus();});
      choices(requested);selectors.hidden=false;render(false);
    } catch { $('comparison-status').textContent='Catalogue could not be loaded. Please retry or browse the catalogue below.'; }
  }
  function landscape() {
    const c=$('landscape-controls');if(!c)return;
    const groups=[...document.querySelectorAll('.landscape-group')];
    const update=()=>{
      let total=0;
      for(const g of groups){
        let n=0;
        for(const card of g.querySelectorAll('.landscape-company')){
          card.hidden=Boolean(($('landscape-sector').value&&g.dataset.sector!==$('landscape-sector').value)||
            ($('landscape-country').value&&!card.dataset.countries.split(' / ').includes($('landscape-country').value))||
            !wordsMatch(card.dataset.search,$('landscape-query').value));
          if(!card.hidden)n++;
        }
        g.hidden=n===0;g.querySelector('h2 small').textContent=n;total+=n;
      }
      $('landscape-count').textContent=total+' matching companies';
      $('landscape-empty').hidden=total!==0;
    };
    c.hidden=false;c.addEventListener('input',update);c.addEventListener('change',update);
  }
  function deals(){
    const c=$('deal-controls');if(!c)return;
    const rows=[...$('deal-table').tBodies[0].rows];
    const update=()=>{
      let n=0;
      for(const r of rows){
        r.hidden=Boolean(($('deal-year').value&&r.dataset.year!==$('deal-year').value)||
          ($('deal-currency').value&&r.dataset.currency!==$('deal-currency').value)||
          ($('deal-round').value&&r.dataset.round!==$('deal-round').value)||
          !wordsMatch(r.textContent+' '+r.dataset.search,$('deal-query').value));
        if(!r.hidden)n++;
      }
      $('deal-count').textContent=n+' matching deals; summary charts above show all recorded deals.';
      $('deal-empty').hidden=n!==0;
    };
    c.hidden=false;c.addEventListener('input',update);c.addEventListener('change',update);
  }
  comparison();landscape();deals();
})();
