const path=require('path');
const ROOT=process.env.S8_WEB||'/var/tmp/glon-card-accounts-stage/web';
const S=require(path.join(ROOT,'student','scheduler.js'));
(async()=>{await S.init(path.join(ROOT,'glon.wasm'),path.join(ROOT,'libs'),path.join(ROOT,'student','scheduler.glon'));
let st=[1000,250,5,0];for(let i=0;i<100;i++)st=S.schedule(st,2,100+i);
const goodCap=st[0];let st2=[1000,250,5,0];for(let i=0;i<100;i++)st2=S.schedule(st2,1,100+i);
console.log(JSON.stringify({version:S.version,goodInterval:goodCap,hardInterval:st2[0],within:goodCap<=3650&&st2[0]<=3650},null,1));})().catch(e=>{console.error(e);process.exit(1)});
