// Offline UI regression tests against the generated site. No external calls or publishing.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const BASE = 'http://127.0.0.1:8765/';
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    for(const viewport of [{width:1440,height:900},{width:390,height:844}]){
      const page=await browser.newPage({viewport,reducedMotion:'reduce'});
      const errors=[]; page.on('pageerror',e=>errors.push(e.message));
      await page.route('**/*',route=>route.request().url().startsWith(BASE)?route.continue():route.abort());
      await page.goto(BASE);await page.waitForSelector('.home-story .home-pic');
      assert.equal(await page.locator('.home-story').count(),3);
      assert.equal(await page.locator('#home-latest .home-live:visible').count(),1);
      await page.click('[data-latest="funding"]');
      assert(await page.locator('[data-highlight="funding"]').isVisible());
      assert(!await page.locator('[data-highlight="news"]').isVisible());
      assert(await page.locator('.home-robot img').isVisible());
      assert.equal(await page.locator('.home-story .home-go').count(),3);
      assert.match(await page.locator('.home-robot h3 a').getAttribute('href'),/^compare-robots/);
      assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
      await page.click('.home-metrics a[data-home-view="robots"]');await page.waitForSelector('#robots-list .card-main');
      for(const view of ['robots','models']){
        await page.goto(BASE+'#/'+view);await page.waitForSelector(`#${view}-list .card-main`);
        const cards=page.locator(`#${view}-list .news-item`),n=await cards.count();
        assert.equal(await page.locator(`#${view}-list .card-main`).count(),n);
        assert.equal(await page.locator(`#${view}-list h3 a[target="_blank"]`).count(),n);
        await cards.first().locator('input[type=checkbox]').check();
        assert(await page.locator(`#${view}-compare`).isVisible());
        assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
      }
      await page.goto(BASE+'#/story');await page.waitForSelector('#story .entry');
      assert(await page.locator('#timeline-title').isVisible());
      assert.equal(await page.locator('.hero-art').count(),0);
      assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
      await page.goto(BASE+'compare-compute.html');await page.waitForSelector('#component-slot-0');
      await page.selectOption('#component-slot-0','jetson-orin-nano-super');
      await page.selectOption('#component-slot-1','raspberry-pi-5');
      assert.equal(await page.locator('#component-output thead th').count(),3);
      assert(await page.locator('#component-output').getByText('Source ↗').count()>0);
      assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
      await page.goto(BASE+'stack-builder.html?sensors=realsense-d455');await page.waitForSelector('#stack-controls:not([hidden])');
      assert.equal(await page.locator('.stack-bom-row').count(),1);
      await page.locator('.stack-bom-row input').nth(1).fill('100');
      assert.match(await page.locator('#stack-total').innerText(),/100/);
      await page.selectOption('#stack-add-compute','jetson-orin-nano-super');
      await page.locator('.stack-picker').first().getByRole('button',{name:'Add',exact:true}).click();
      assert.equal(await page.locator('.stack-bom-row').count(),2);
      assert.match(await page.locator('#stack-total').innerText(),/Partial quoted subtotal/);
      assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
      await page.click('#stack-reset');assert.equal(await page.locator('.stack-bom-row').count(),0);
      await page.goto(BASE+'compare-sensors.html');await page.waitForSelector('#component-slot-0');
      await page.selectOption('#component-slot-0','realsense-d455');
      assert.match(await page.locator('#component-output').innerText(),/RealSense D455/);
      await page.goto(BASE+'compare-actuators.html');await page.waitForSelector('#component-slot-0');
      await page.selectOption('#component-slot-0','dynamixel-xm430-w350');
      assert.match(await page.locator('#component-output').innerText(),/Stall torque/);
      await page.goto(BASE+'sensors.html');await page.waitForSelector('.directory-controls:not([hidden])');
      await page.fill('#directory-query','RealSense');
      const {products}=await (await page.request.get(BASE+'data/sensors.json')).json();
      const realSense=products.filter(p=>JSON.stringify(p).includes('RealSense')).length;assert(realSense>1);
      assert.match(await page.locator('#directory-count').innerText(),new RegExp(`${realSense} of `));
      // A link to another tab is drawn without waiting for the timeline, and never shows Home.
      let release;const held=new Promise(r=>{release=r;});
      const slow=await browser.newPage({viewport,reducedMotion:'reduce'});
      await slow.route('**/*',async route=>{const u=route.request().url();if(!u.startsWith(BASE))return route.abort();if(u.includes('timeline.json'))await held;await route.continue();});
      await slow.goto(BASE+'#/robots');await slow.waitForSelector('#robots-list .card-main');
      assert(!await slow.locator('#view-home').isVisible());
      release();await slow.waitForFunction(()=>document.title.startsWith('Robots'));
      assert(await slow.locator('#robots-list .card-main').count()>0);
      await slow.close();
      // Back returns to the reading position after using the menu.
      await page.goto(BASE+'#/story');await page.waitForSelector('#story .entry');
      await page.evaluate(()=>scrollTo(0,3000));await page.waitForTimeout(200);
      await page.evaluate(()=>document.querySelector('.views a[data-view="robots"]').click());
      await page.waitForSelector('#robots-list .card-main');assert.equal(await page.evaluate(()=>scrollY),0);
      await page.goBack();await page.waitForFunction(()=>scrollY>2000);
      // The Funding table follows the order menu.
      await page.goto(BASE+'#/funding');await page.waitForSelector('#funding-body tr[data-year]',{state:'attached'});
      const years=()=>page.locator('#funding-body tr').evaluateAll(l=>[l[0].dataset.year,l.at(-1).dataset.year].map(Number));
      let [top,bottom]=await years();assert(top>bottom);
      await page.selectOption('#order','old');[top,bottom]=await years();assert(top<bottom);
      // Saving in a second tab keeps what the first one saved.
      const visitor=await browser.newContext({viewport});
      await visitor.route('**/*',route=>route.request().url().startsWith(BASE)?route.continue():route.abort());
      const first=await visitor.newPage(),second=await visitor.newPage();
      for(const [tab,view] of [[first,'robots'],[second,'models']]){await tab.goto(BASE+'#/'+view);await tab.waitForSelector(`#${view}-list .hub-save`);}
      await first.locator('#robots-list .hub-save').nth(0).click();
      await second.locator('#models-list .hub-save').nth(0).click();
      await first.locator('#robots-list .hub-save').nth(1).click();
      assert.equal(await first.evaluate(()=>JSON.parse(localStorage.getItem('physical-ai-hub-saved-v1')).length),3);
      await visitor.close();
      // The LinkedIn button carries the visitor's filters.
      await page.goto(BASE+'#/jobs');await page.waitForSelector('#jobs-body a');
      await page.selectOption('#jobs-region','india');await page.selectOption('#jobs-age','7');await page.fill('#jobs-q','controls');
      const linkedIn=new URL(await page.locator('#jobs-linkedin').getAttribute('href')).searchParams;
      assert.deepEqual(['keywords','location','f_TPR'].map(k=>linkedIn.get(k)),['robotics controls','India','r604800']);
      // Dates and regions, read from the west coast of America.
      const west=await (await browser.newContext({viewport,timezoneId:'America/Los_Angeles'})).newPage();
      const places=['Fremont Office','Washington, D.C.','Austin, TX','Munich, DE','Wallingford','Toronto, ON'];
      await west.route('**/*',route=>{const u=route.request().url();if(!u.startsWith(BASE))return route.abort();
        if(u.endsWith('/jobs.json'))return route.fulfill({json:{updated:'2026-01-15T00:00:00Z',companies:[{name:'A',board:'https://a.co',open:6}],jobs:places.map((location,i)=>({title:'Engineer '+i,company:'A',location,url:'https://a.co/'+i,posted:'2026-01-15'}))}});
        route.continue();});
      await west.goto(BASE+'#/jobs');await west.waitForSelector('#jobs-body a');
      assert.match(await west.locator('#jobs-body .date').first().innerText(),/Jan 15, 2026/);
      for(const [region,count] of [['us',3],['europe',2]]){await west.selectOption('#jobs-region',region);assert.equal(await west.locator('#jobs-body a').count(),count,region);}
      await west.context().close();
      // Timeline: a company link lists that organization only, typing filters after a pause, and icons do not overlap.
      await page.goto(BASE+'#/list?q=%22Embo%22');await page.waitForFunction(()=>document.querySelectorAll('#view-list tbody tr').length===1);
      await page.goto(BASE+'#/story');await page.waitForSelector('#story .entry');
      assert.equal(await page.evaluate(()=>{const n=[...document.querySelectorAll('#story .node')].map(e=>e.getBoundingClientRect());return n.filter((a,i)=>n.slice(i+1,i+4).some(b=>a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom)).length;}),0);
      const all=await page.locator('#story .entry').count();
      await page.locator('#q').pressSequentially('waymo');await page.waitForFunction(n=>{const c=document.querySelectorAll('#story .entry').length;return c>0&&c<n;},all);
      assert.equal(await page.locator('#q').inputValue(),'waymo');
      // Site search does not claim "no matches" while it is still loading.
      const searching=await browser.newPage({viewport});let answer;const wait=new Promise(r=>{answer=r;});
      await searching.route('**/*',async route=>{const u=route.request().url();if(!u.startsWith(BASE))return route.abort();if(/data\/search/.test(u))await wait;await route.continue();});
      await searching.goto(BASE+'sensors.html');await searching.keyboard.press('Control+k');
      if(!await searching.locator('dialog[open] input').count())await searching.locator('button[aria-label*="Search"]').first().click();
      await searching.locator('dialog[open] input').first().fill('waymo');
      assert.match(await searching.locator('dialog[open]').innerText(),/Loading search/);assert.doesNotMatch(await searching.locator('dialog[open]').innerText(),/No matches/);
      answer();await searching.waitForFunction(()=>/Showing \d+ of/.test(document.querySelector('dialog[open]').innerText));
      await searching.close();
      // Short screens: the toolbar scrolls away. Narrow ones: the Latest switch fits.
      await page.setViewportSize({width:844,height:390});await page.goto(BASE+'#/story');await page.waitForSelector('#story .entry');
      await page.evaluate(()=>scrollTo(0,3000));
      assert(await page.evaluate(()=>document.querySelector('#toolbar').getBoundingClientRect().bottom<0));
      await page.setViewportSize({width:320,height:700});await page.goto(BASE+'#/home');await page.waitForSelector('.home-robot h3');
      assert(await page.evaluate(()=>document.querySelector('[data-latest="funding"]').getBoundingClientRect().right<=innerWidth));
      await page.goto(BASE+'funding-analytics.html');await page.waitForSelector('#deal-controls:not([hidden])');
      assert(await page.evaluate(()=>[...document.querySelectorAll('#deal-controls :is(input,select)')].every(e=>e.getBoundingClientRect().right<=innerWidth)));
      assert(await page.locator('#deal-table tbody td:first-child').first().evaluate(e=>{const r=document.createRange();r.selectNodeContents(e);return r.getClientRects().length===1;}));
      // Keyboard: focus stays where the visitor is working. A fresh visitor also has the cookie bar.
      const keys=await browser.newPage({viewport,reducedMotion:'reduce'});keys.on('pageerror',e=>errors.push(e.message));
      await keys.clock.install();
      await keys.route('**/*',route=>route.request().url().startsWith(BASE)?route.continue():route.abort());
      const at=()=>keys.evaluate(()=>{const e=document.activeElement;return e.id||e.dataset.open||e.dataset.saveTitle||e.className||e.textContent.trim()||e.tagName;});
      await keys.goto(BASE+'#/robots');await keys.waitForSelector('#robots-list .card-main');
      assert.match(await keys.locator('#robots-list label.check').first().innerText(),/Compare\s+\S/);
      const hidden=[];
      for(let i=0;i<60;i++){await keys.keyboard.press('Tab');
        const bad=await keys.evaluate(()=>{const e=document.activeElement,b=document.querySelector('.consent').getBoundingClientRect(),r=e.getBoundingClientRect();return !e.closest('.consent')&&r.height&&r.top>=b.top&&r.top<innerHeight?e.outerHTML.slice(0,120):'';});if(bad)hidden.push(bad);}
      assert.deepEqual(hidden,[]);
      await keys.goto(BASE+'#/events');await keys.waitForSelector('#events-list a');
      await keys.locator('#events-list a').nth(4).focus();
      await keys.evaluate(()=>{window.held=document.activeElement;});await keys.clock.runFor(61000);
      assert(await keys.evaluate(()=>held.isConnected&&held===document.activeElement));
      await keys.goto(BASE+'#/story?q=zzzz');await keys.waitForSelector('#clear-empty');await keys.locator('#clear-empty').press('Enter');
      assert.equal(await at(),'timeline-title');
      // An open entry: the cookie bar stays usable, covered controls are skipped, and Back returns to the entry's card.
      await keys.waitForSelector('#story [data-open]');
      const opener=keys.locator('#story [data-open]').nth(2),id=await opener.getAttribute('data-open');
      await opener.focus();await keys.keyboard.press('Enter');await keys.waitForSelector('#detail:not([hidden])');
      assert(await keys.evaluate(()=>{const b=document.querySelector('.consent [data-choice="yes"]').getBoundingClientRect();return document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)?.dataset.choice==='yes';}));
      for(let i=0;i<25;i++){await keys.keyboard.press('Shift+Tab');
        assert(await keys.evaluate(()=>{const e=document.activeElement,r=e.getBoundingClientRect(),d=document.querySelector('#detail');return e===document.body||e.closest('#detail,.consent')||!r.width||r.left+r.width/2<=d.offsetLeft;}),'focus behind the entry');}
      await keys.goBack();await keys.waitForSelector('#detail',{state:'hidden'});assert.equal(await at(),id);
      assert.equal(await keys.locator('[data-covered]').count(),0);
      await keys.click('.consent [data-choice="no"]');
      assert.equal(await keys.evaluate(()=>getComputedStyle(document.documentElement).getPropertyValue('--consent-h')),'');
      // Saved window: unsaving moves to the next saved item, then to the Saved button.
      await keys.goto(BASE+'#/robots');await keys.waitForSelector('#robots-list .hub-save');
      for(const i of [0,1])await keys.locator('#robots-list .hub-save').nth(i).click();
      await keys.locator('.hub-control.has-saved').click();await keys.waitForSelector('dialog[open] .hub-result');
      for(const left of [1,0]){await keys.locator('dialog[open] .hub-result .hub-save').first().press('Enter');
        assert.equal(await keys.locator('dialog[open] .hub-result').count(),left);
        assert.match(await keys.evaluate(()=>document.activeElement.textContent),left?/^Saved$/:/^Saved \(0\)$/);}
      // Stack Builder: a quantity change keeps the next field; Remove moves to the next part.
      await keys.goto(BASE+'stack-builder.html?sensors=realsense-d455&compute=jetson-orin-nano-super');await keys.waitForFunction(()=>document.querySelectorAll('.stack-bom-row').length===2);
      await keys.locator('.stack-bom-row input').first().fill('3');await keys.keyboard.press('Tab');await keys.keyboard.type('100');
      assert.match(await keys.locator('#stack-total').innerText(),/300/);assert.match(await keys.locator('#stack-flow').innerText(),/× 3/);
      await keys.locator('.stack-remove').first().press('Enter');assert.match(await at(),/stack-remove/);
      await keys.close();
      assert.equal(errors.length,0,errors.join('\n'));
      console.log('PASS',viewport.width, 'Timeline, comparison, stack, product filters and overflow');
      await page.close();
    }
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exit(1);});
