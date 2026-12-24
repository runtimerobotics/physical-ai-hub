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
      assert.equal(errors.length,0,errors.join('\n'));
      console.log('PASS',viewport.width, 'Timeline, comparison, stack, product filters and overflow');
      await page.close();
    }
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exit(1);});
