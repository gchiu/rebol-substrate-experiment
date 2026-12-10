const { chromium } = require('playwright');
const BASE=process.env.S8_BASE||'https://160.30.240.168:9456';
const BASIC=process.env.S8_BASIC_USER?{username:process.env.S8_BASIC_USER,password:process.env.S8_BASIC_PASS||''}:null;
const USER=process.env.S8_USER, PASS=process.env.S8_PASS;
async function login(page){await page.goto(BASE+'/student/',{waitUntil:'domcontentloaded'});await page.evaluate(async({u,p})=>{const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({username:u,password:p}).toString()});if(!r.ok)throw new Error('login '+r.status);},{u:USER,p:PASS});await page.reload({waitUntil:'domcontentloaded'});await page.waitForFunction(()=>window.Cloud&&window.Learner&&window.__schedule,null,{timeout:20000});await page.waitForFunction(()=>Cloud.pendingCount()===0,null,{timeout:20000}).catch(()=>{});await page.waitForTimeout(1500);}
async function add(page,key){await page.evaluate((key)=>{const L=Learner,ps=L.loadProfiles();const id=localStorage.getItem('glon-cloud-profile-v1:'+(localStorage.getItem('glon-cloud-student-v1')||''));let p=ps.find(x=>x.id===id)||L.getActive()||ps[ps.length-1];L.review(p,key,'recall',2,L.nowDay(),window.__schedule);L.saveProfiles(ps);},key);}
async function events(page){return page.evaluate(async()=>{let after='',rows=[];for(;;){const r=await fetch('/api/sync?course=cantonese-foundations&after='+encodeURIComponent(after));const d=await r.json();rows.push(...(d.rows||[]));if(d.done||!d.next)break;after=d.next;}return rows;});}
(async()=>{const b=await chromium.launch({headless:true});const opts={ignoreHTTPSErrors:true,serviceWorkers:'block',...(BASIC?{httpCredentials:BASIC}:{})};
const pages=[];for(let i=0;i<3;i++){const c=await b.newContext({...opts,viewport:{width:800+i*50,height:700}});const p=await c.newPage();await login(p);pages.push(p);}
const RUN=Date.now();
const shared='cantonese-foundations:expr:s8-three-'+RUN+'-shared';
for(let i=0;i<3;i++){await add(pages[i],shared);for(let j=0;j<3;j++)await add(pages[i],shared+'-'+j);}
await Promise.all(pages.map(p=>p.evaluate(()=>{window.__f=Cloud.flush();})));
await Promise.all(pages.map(p=>p.evaluate(()=>window.__f)));
for(const p of pages)await p.waitForFunction(()=>Cloud.pendingCount()===0,null,{timeout:30000});
const rows=await events(pages[0]);const ev=[];for(const row of rows)for(const h of (row.state&&row.state.history)||[])if(h.itemKey&&h.itemKey.includes('s8-three-'+RUN+'-'))ev.push(h);
const result={shared:ev.filter(e=>e.itemKey===shared).length,all:ev.length,unique:new Set(ev.map(e=>e.id)).size,keys:[...new Set(ev.map(e=>e.itemKey))],status:await Promise.all(pages.map(p=>p.evaluate(()=>Cloud.status())))};
if(result.shared!==3||result.all!==result.unique||result.status.some(x=>x!=='Synced.')){console.error('ASSERT',JSON.stringify(result));throw new Error('three-device assertion failed');}
console.log(JSON.stringify(result,null,1));
await b.close();})().catch(e=>{console.error(e);process.exit(1)});
