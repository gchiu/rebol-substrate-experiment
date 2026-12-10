const { chromium } = require('playwright');
const BASE=process.env.S8_BASE||'https://127.0.0.1:9458';
const USER=process.env.S8_USER, PASS=process.env.S8_PASS;
const BASIC=process.env.S8_BASIC_USER?{username:process.env.S8_BASIC_USER,password:process.env.S8_BASIC_PASS||''}:null;
async function login(page){await page.goto(BASE+'/student/',{waitUntil:'domcontentloaded'});await page.evaluate(async({u,p})=>{const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({username:u,password:p}).toString()});if(!r.ok)throw new Error('login '+r.status);},{u:USER,p:PASS});await page.reload({waitUntil:'domcontentloaded'});await page.waitForFunction(()=>window.Cloud&&window.Learner&&window.__schedule&&window.__glonState,null,{timeout:20000});await page.waitForFunction(()=>window.Cloud.pendingCount()===0,null,{timeout:20000}).catch(()=>{});await page.waitForTimeout(2000);}
async function add(page,key,n=1){await page.evaluate(({key,n})=>{const L=Learner,ps=L.loadProfiles();const id=localStorage.getItem('glon-cloud-profile-v1:' + (localStorage.getItem('glon-cloud-student-v1')||''));let p=ps.find(x=>x.id===id)||L.getActive()||ps[ps.length-1];if(!p){p=L.newProfile('P');ps.push(p);L.saveProfiles(ps);}for(let i=0;i<n;i++)L.review(p,key,'recall',2,L.nowDay(),window.__schedule);L.saveProfiles(ps);},{key,n});}
async function wait0(page){await page.waitForFunction(()=>Cloud.pendingCount()===0,null,{timeout:30000});}
(async()=>{const b=await chromium.launch({headless:true});const opts={ignoreHTTPSErrors:true,serviceWorkers:'block',...(BASIC?{httpCredentials:BASIC}:{})};
const A=await b.newContext({...opts,viewport:{width:1200,height:800}}),B=await b.newContext({...opts,viewport:{width:390,height:844},isMobile:true,hasTouch:true});
const a=await A.newPage(),c=await B.newPage(); for(const pg of [a,c]){pg.on('console',m=>console.log('PAGE',m.type(),m.text()));pg.on('pageerror',e=>console.log('PAGEERR',e.message));}await login(a);await login(c);
const RUN=Date.now();
const keyA='cantonese-foundations:expr:s8-stale-A-'+RUN;
await add(a,keyA);await a.evaluate(()=>{window.__f=Cloud.flush()});await a.evaluate(()=>window.__f);await wait0(a);
const before=await c.evaluate(()=>({n:__glonState().current.history.length,ids:__glonState().current.history.map(h=>h.itemKey)}));
await c.evaluate(()=>Cloud.pullMerge(false));await c.waitForTimeout(800);
const after=await c.evaluate((keyA)=>({n:__glonState().current.history.length,has:__glonState().current.history.some(h=>h.itemKey===keyA),item:!!(__glonState().current.items[keyA]&&__glonState().current.items[keyA].recall),ids:Object.keys(__glonState().current.items).filter(k=>k.includes('s8-stale'))}),keyA);
const keyB='cantonese-foundations:expr:s8-stale-B-'+RUN;await add(c,keyB);await c.evaluate(()=>{window.__f=Cloud.flush()});await c.evaluate(()=>window.__f);await wait0(c);
const server=await c.evaluate(async({keyA,keyB})=>{let after='',rows=[];for(;;){const r=await fetch('/api/sync?course=cantonese-foundations&after='+encodeURIComponent(after));const d=await r.json();rows.push(...(d.rows||[]));if(d.done||!d.next)break;after=d.next;}const ev=[];for(const row of rows)for(const h of (row.state&&row.state.history)||[])if(h.itemKey===keyA||h.itemKey===keyB)ev.push(h);return {events:ev.length,ids:[...new Set(ev.map(e=>e.id))].length,items:[...new Set(ev.map(e=>e.itemKey))]};},{keyA,keyB});
// B3: long key, 100 events
const longKey='cantonese-foundations:expr:'+'我今日有啲餓餓哋，想食啲甜甜哋嘅嘢。'.repeat(3);await add(c,longKey,100);await c.evaluate(()=>{window.__f2=Cloud.flush()});await c.evaluate(()=>window.__f2);await wait0(c);
const rows=await c.evaluate(async()=>{let after='',rows=[];for(;;){const r=await fetch('/api/sync?course=cantonese-foundations&after='+encodeURIComponent(after));const d=await r.json();rows.push(...(d.rows||[]));if(d.done||!d.next)break;after=d.next;}return rows.filter(r=>r.lesson.startsWith('__srs_h_')||r.lesson.startsWith('__srs_')).map(r=>({lesson:r.lesson,bytes:JSON.stringify(r.state).length,events:(r.state.history||[]).length}));});
const device=await c.evaluate(()=>localStorage.getItem('glon-cloud-device-v1'));
const own=rows.filter(r=>r.lesson.includes(device));
const long={pending:await c.evaluate(()=>Cloud.pendingCount()),debug:await c.evaluate(()=>Cloud.debug),rows:rows.length,ownRows:own.length,maxBytes:Math.max(...own.map(r=>r.bytes)),events:rows.reduce((n,r)=>n+r.events,0)};
if(!after.item||server.ids!==2||long.maxBytes>=8192||long.pending!==0){console.error('ASSERT',JSON.stringify({after,server,long}));throw new Error('state/chunk assertion failed');}
console.log(JSON.stringify({before,after,server,long},null,1));
await b.close();})().catch(e=>{console.error(e);process.exit(1)});
