const { chromium } = require('playwright');
const BASE=process.env.S8_BASE||'https://127.0.0.1:9458', USER=process.env.S8_USER, PASS=process.env.S8_PASS;
(async()=>{const b=await chromium.launch({headless:true});const c=await b.newContext({ignoreHTTPSErrors:true,serviceWorkers:'block',viewport:{width:1200,height:800}});const p=await c.newPage();
let reqs=0,bytes=0; p.on('request',r=>{if(r.url().includes('/api/sync'))reqs++;}); p.on('response',async r=>{if(r.url().includes('/api/sync')){const h=r.headers(); bytes+=Number(h['content-length']||0);}});
await p.goto(BASE+'/student/',{waitUntil:'domcontentloaded'});
await p.evaluate(async({u,pw})=>{const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({username:u,password:pw}).toString()});if(!r.ok)throw new Error('login '+r.status);},{u:USER,pw:PASS});
await p.route('**/api/sync**',async r=>{await new Promise(x=>setTimeout(x,1500));await r.continue();});
const t0=Date.now(); await p.reload({waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.Cloud&&window.Learner&&window.__glonState&&window.__glonState().current,null,{timeout:20000});
await p.waitForFunction(()=>{const s=Cloud.status();return /Cloud progress loaded|Synced|pending changes queued/.test(s)||Cloud.pendingCount()===0;},null,{timeout:120000});
// settle a moment for the first page loop to finish
await p.waitForTimeout(300);
try{await p.waitForFunction(()=>Cloud.pendingCount()===0,null,{timeout:15000});}catch(e){}
const t=Date.now()-t0;
const state=await p.evaluate(()=>({status:Cloud.status(),pending:Cloud.pendingCount(),keys:Cloud.pendingKeys().slice(0,3),debug:Cloud.debug,items:Object.keys(__glonState().current.items||{}).length,hist:(__glonState().current.history||[]).length}));
console.log(JSON.stringify({user:USER,ms:t,reqs,bytes,jsHeap:await p.evaluate(()=>performance.memory?performance.memory.usedJSHeapSize:null),state})); await b.close();})().catch(e=>{console.error(e);process.exit(1)});
