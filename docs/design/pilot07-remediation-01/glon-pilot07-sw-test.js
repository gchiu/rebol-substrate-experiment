const { chromium } = require('playwright');
const BASE='https://127.0.0.1:9467';
const USER='canto', PASS='test';
async function cacheInfo(p){
  return p.evaluate(async()=>{
    const keys=await caches.keys(); const out={};
    for(const k of keys){const c=await caches.open(k); const reqs=await c.keys(); out[k]=reqs.map(r=>new URL(r.url).pathname);}
    return out;
  });
}
async function login(p,user,pw){
  await p.locator('input[placeholder="Username"]').fill(user);
  await p.locator('input[placeholder="Password"]').fill(pw);
  await Promise.all([p.waitForNavigation({waitUntil:'networkidle'}).catch(()=>{}),p.getByRole('button',{name:'Sign in'}).click()]);
  await p.waitForTimeout(1200);
}
(async()=>{
 const b=await chromium.launch({headless:true,args:['--no-sandbox','--ignore-certificate-errors']});
 // Fresh install + API cache check + account switch.
 const ctx=await b.newContext({ignoreHTTPSErrors:true,httpCredentials:{username:USER,password:PASS},viewport:{width:1280,height:900}});
 const p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 await p.goto(BASE+'/student/',{waitUntil:'networkidle'}); await p.waitForTimeout(1500);
 const sw=await p.evaluate(async()=>{const r=await navigator.serviceWorker.ready; return {active:!!r.active,controller:!!navigator.serviceWorker.controller};});
 await login(p,'p07b2','p07-new6-password');
 const cache1=await cacheInfo(p);
 const apiCached1=Object.values(cache1).flat().filter(x=>x.startsWith('/api/'));
 console.log('fresh sw',sw,'apiCached',apiCached1,'cacheKeys',Object.keys(cache1));
 // Sign out, sign in second account.
 await p.getByRole('button',{name:'Sign out'}).click(); await p.waitForTimeout(800);
 await login(p,'p07a','p07-demo-password');
 const cloud=await p.locator('#cloud-slot').innerText();
 const cache2=await cacheInfo(p); const apiCached2=Object.values(cache2).flat().filter(x=>x.startsWith('/api/'));
 console.log('switch cloud',JSON.stringify(cloud.split('\n')[0]),'apiCached',apiCached2);
 await ctx.close();

 // Migration from pilot-04 and pilot-06 caches.
 const mctx=await b.newContext({ignoreHTTPSErrors:true,httpCredentials:{username:USER,password:PASS}});
 const mp=await mctx.newPage();
 await mp.goto(BASE+'/version.js');
 await mp.evaluate(async()=>{
   for(const v of ['20261210-srs9-pilot-04','20261211-srs9-pilot-06']){
     const c=await caches.open('glon-static-'+v);
     await c.put('/api/session',new Response('{"student":{"username":"leak"}}',{headers:{'Content-Type':'application/json'}}));
     await c.put('/api/sync',new Response('{"rows":[]}',{headers:{'Content-Type':'application/json'}}));
   }
 });
 await mp.goto(BASE+'/student/',{waitUntil:'networkidle'}); await mp.waitForTimeout(2000);
 const mc=await cacheInfo(mp);
 console.log('after migration keys',Object.keys(mc),'old04',!!mc['glon-static-20261210-srs9-pilot-04'],'old06',!!mc['glon-static-20261211-srs9-pilot-06'],'api',Object.values(mc).flat().filter(x=>x.startsWith('/api/')));
 await mctx.close();
 await b.close();
 console.log('errors',errs.slice(0,3));
})().catch(e=>{console.error('FAIL',e);process.exit(1)});
