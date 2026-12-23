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
      await page.fill('#directory-query','RealSense');assert.match(await page.locator('#directory-count').innerText(),/1 of /);
      assert.equal(errors.length,0,errors.join('\n'));
      console.log('PASS',viewport.width, 'Timeline, comparison, stack, product filters and overflow');
      await page.close();
    }
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exit(1);});
