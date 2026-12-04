
const { chromium }=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const base='http://127.0.0.1:8765';
const world='/quizzes/world-bhugol-ras-pyq.html';
const walk = d=>fs.readdirSync(d,{withFileTypes:true}).flatMap(x=>x.isDirectory()?walk(d+'/'+x.name):x.name.endsWith('.html')?[d+'/'+x.name]:[]);
const alternate=[
  '/', world, '/quizzes/', '/current-affairs/2026-12-04.html',
  '/rajasthan-bhugol-ch01a-sthiti-vistar.html',
  ...['vacancy','quiz','modern-india-qa'].map(d=>'/'+walk(d).find(p=>p.endsWith('.html'))),
  ...fs.readdirSync('.').filter(p=>/^ES.*\.html$/.test(p)).slice(0,2).map(p=>'/'+p)
];
function isHtmlResponse(res){return res&&res.ok()&&res.headers()['content-type']?.includes('text/html')}
async function test(width){
 const browser=await chromium.launch();
 const context=await browser.newContext({viewport:{width,height:900},reducedMotion:'reduce'});
 await context.route('**/*', route=>route.request().url().startsWith(base)?route.continue():route.abort());
 const page=await context.newPage(), errors=[];
 page.on('pageerror',e=>{if(/nied-site-theme/.test(e.stack||''))errors.push(e.message)});
 const go=async(path)=>{
   const res=await page.goto(base+path,{waitUntil:'domcontentloaded'});
   assert(isHtmlResponse(res),path+' invalid response');
   const btn=page.locator('#nied-site-theme-button');
   await btn.waitFor({state:'visible'});
   assert.equal(await btn.count(),1); assert.equal(await page.locator('#themeTgl:visible,#quiz-theme:visible').count(),0);
   const inView=await btn.evaluate(e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.left>=0&&r.bottom<=innerHeight&&r.right<=innerWidth});
   assert(inView,path+' toggle outside viewport at '+width);
   return btn;
 };
 let btn=await go('/');
 assert.equal(await btn.getAttribute('aria-pressed'),'false');
 const light=await page.locator('body').evaluate(e=>getComputedStyle(e).backgroundColor)
 await btn.click(); assert.equal(await btn.getAttribute('aria-pressed'),'true');
 const dark=await page.locator('body').evaluate(e=>getComputedStyle(e).backgroundColor)
 assert.notEqual(dark,light,'Homepage background must change in dark mode');
 for(const path of alternate.slice(1)){
   btn=await go(path);
   assert.equal(await btn.getAttribute('aria-pressed'),'true',path+' lost dark preference');
 }
 btn=await go(world);
 await page.locator('#q1 .choice').nth(1).click();
 await page.locator('#q1 .solution summary').click();
 await page.locator('[data-quiz-lang=en]').click();
 assert.equal(await btn.getAttribute('aria-label'),'Dark mode');
 assert.match(await page.locator('#q1 .feedback').innerText(),/Incorrect/i);
 assert.equal(await page.locator('html').getAttribute('data-theme'),'dark');
 await btn.click();
 assert.equal(await page.locator('html').getAttribute('data-theme'),'light');
 assert.match(await page.locator('#result-score').innerText(),/Incorrect: 1/i);
 assert(await page.locator('#q1 .solution').getAttribute('open')!==null);
 assert.equal(await page.locator('article.question').count(),19);
 assert.equal(await page.locator('a[download]').getAttribute('href'),'./world-bhugol-ras-pyq.pdf');
 assert.match(await page.locator('.teacher-board-pdf').getAttribute('href'),/^https:\/\/drive\.google\.com\/file\//);
 btn=await go('/');
 assert.equal(await btn.getAttribute('aria-pressed'),'false');
 assert.equal(await page.locator('body').evaluate(e=>getComputedStyle(e).backgroundColor),light,'Light mode colour drift');
 assert.deepEqual(errors,[]);
 await browser.close();
 console.log(width+'px passed: shared navigation preference, one toggle, original light background, World quiz compatibility');
}
(async()=>{for(const width of [320,375,1366])await test(width)})().catch(e=>{console.error(e);process.exit(1)});
