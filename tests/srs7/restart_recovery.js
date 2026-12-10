const { chromium } = require('playwright');
const { spawn } = require('child_process');
const https = require('https');
const fs = require('fs');
const crypto = require('crypto');
const DIR = process.env.S7_RESTART_DIR || '/tmp/srs7-restart';
const RUSER = process.env.S7_RESTART_USER || ('s7restart-' + Date.now());
const RPASS = process.env.S7_RESTART_PASS || crypto.randomBytes(12).toString('hex');
const PORT = Number(process.env.S7_RESTART_PORT || 9459);
const BIN = process.env.S7_BIN || '/home/graham/scratch/glon-runtime-a4133ff6-o2/glon';
const MOD = process.env.S7_MOD || '/home/graham/scratch/glon-runtime-a4133ff6-o2/modules/web.glon';
let child = null;
function startServer() {
  child = spawn(BIN, ['--http-bridge','--host-bridge','native',
    '--http-cert','/home/graham/repos/glon-acct-r/tests/https-g1/.cert/server.pem',
    '--http-bind','127.0.0.1','--http-max-body','12288',
    '--http-root',process.env.S7_WEB || '/var/tmp/glon-card-accounts-stage/web','--io-root',DIR,
    '--allow-file-read','--allow-file-write',MOD,DIR+'/app.glon'],
    { cwd: DIR, stdio: ['ignore', fs.openSync(DIR+'/server.log','a'), fs.openSync(DIR+'/server.log','a')] });
  return new Promise((resolve, reject) => {
    const t0 = Date.now();
    const tick = () => {
      const r = https.request({host:'127.0.0.1',port:PORT,path:'/api/session',method:'GET',rejectUnauthorized:false,timeout:1000}, (res)=>{res.resume();resolve();});
      r.on('error',()=>{ if(Date.now()-t0>15000) reject(new Error('server start timeout')); else setTimeout(tick,100); });
      r.end();
    };
    tick();
  });
}
function stopServer(){ return new Promise((resolve)=>{ if(!child){resolve();return;} child.once('exit',()=>{child=null;resolve();}); child.kill('SIGTERM'); setTimeout(()=>{ if(child){child.kill('SIGKILL');} },3000); }); }
function api(path, method='GET', body=null, headers={}) {
  return new Promise((resolve,reject)=>{
    const h=Object.assign({},headers);
    if(body!==null) h['Content-Length']=Buffer.byteLength(body);
    const r=https.request({host:'127.0.0.1',port:PORT,path,method,rejectUnauthorized:false,headers:h},(res)=>{let b='';res.on('data',d=>b+=d);res.on('end',()=>resolve({status:res.statusCode,body:b,headers:res.headers}));});
    r.on('error',reject); if(body!==null) r.write(body); r.end();
  });
}
const form = (o)=>new URLSearchParams(o).toString();
(async()=>{
  await startServer();
  // fresh disposable account
  let r=await api('/api/teacher/hash','POST',form({password:RPASS}),{'Content-Type':'application/x-www-form-urlencoded','X-Glon-Teacher':'1'});
  const h=JSON.parse(r.body);
  await api('/api/teacher/students?username=s7restart&display_name=S7+Restart','POST',form({salt:h.salt,hash:h.hash}),{'Content-Type':'application/x-www-form-urlencoded','X-Glon-Teacher':'1'});
  const browser=await chromium.launch({headless:true});
  const ctx=await browser.newContext({ignoreHTTPSErrors:true,serviceWorkers:'block',viewport:{width:1200,height:800}});
  let page=await ctx.newPage();
  const login=async(p)=>{ await p.goto(`https://127.0.0.1:${PORT}/student/`,{waitUntil:'domcontentloaded'});
    await p.evaluate(async()=>{const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({username:RUSER,password:RPASS}).toString()});if(!r.ok)throw new Error('login '+r.status);});
    await p.reload({waitUntil:'domcontentloaded'});
    await p.waitForFunction(()=>window.Cloud&&window.Learner&&window.__schedule,null,{timeout:20000});
    await p.waitForFunction(()=>!!localStorage.getItem('glon-cloud-profile-v1'),null,{timeout:20000}).catch(()=>{});
    await p.waitForFunction(()=>Cloud.pendingCount()===0,null,{timeout:20000}).catch(()=>{});
  };
  await login(page);
  await page.route('**/api/lesson?**',async route=>{ if(route.request().method()==='PUT'){await route.abort();return;} await route.continue(); });
  await page.evaluate(()=>{const L=Learner,ps=L.loadProfiles(),id=localStorage.getItem('glon-cloud-profile-v1');let pr=ps.find(x=>x.id===id)||ps[0];if(!pr){pr=L.newProfile('P');ps.push(pr);localStorage.setItem('glon-cloud-profile-v1',pr.id);}L.review(pr,'cantonese-foundations:expr:s7-restart','recall',2,L.nowDay(),window.__schedule);L.saveProfiles(ps);});
  await page.evaluate(()=>{window.__f=Cloud.flush();});
  await page.evaluate(()=>window.__f).catch(()=>{});
  await page.waitForTimeout(400);
  const before=await page.evaluate(()=>({p:Cloud.pendingCount(),t:Cloud.status(),k:Cloud.pendingKeys()}));
  await page.close();
  await stopServer();
  await startServer();
  page=await ctx.newPage();
  await page.unroute('**/api/lesson?**');
  await login(page);
  const t0=Date.now(); let after=null;
  while(Date.now()-t0<30000){ after=await page.evaluate(()=>({p:Cloud.pendingCount(),t:Cloud.status()})); if(after.p===0) break; await page.waitForTimeout(100); }
  const rows=await page.evaluate(async()=>{let after='',all=[];for(;;){const r=await fetch('/api/sync?course=cantonese-foundations&after='+encodeURIComponent(after));const d=await r.json();all.push(...(d.rows||[]));if(d.done||!d.next)break;after=d.next;}return all;});
  const events=[]; for(const row of rows) for(const e of (row.state&&row.state.history)||[]) if(e.itemKey==='cantonese-foundations:expr:s7-restart') events.push(e);
  console.log(JSON.stringify({before,after,server:{total:events.length,unique:new Set(events.map(e=>e.id)).size}},null,1));
  await browser.close(); await stopServer();
})().catch(async e=>{console.error(e); await stopServer(); process.exit(1);});
