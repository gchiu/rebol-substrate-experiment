# A well-behaved student: session, sync and a small save every ~2 s; logs latency/status.
import sys, json, time, random
sys.path.insert(0, sys.argv[1]+"/t"); import gl
W=sys.argv[1]; user=sys.argv[2]; dur=float(sys.argv[3]); tag=sys.argv[4]
acc=json.load(open(W+"/t/accounts.json")); s=gl.Student(user,acc[user])
st,b,dt=s.login(); out=[("login",time.time(),st,dt)]
ver=0; key="cantonese-foundations:vocab:"+user
for r in s.sync()[1]:
    if r["lesson"]=="fsi-02-day-06": ver=r["version"]
end=time.time()+dur; n=0
while time.time()<end:
    t=time.time(); st,b,_,dt=gl.req("GET","/api/session",None,s.H()); out.append(("session",t,st,dt))
    t=time.time(); st,rows=s.sync(); out.append(("sync",t,st,time.time()-t))
    state={"items":{},"history":[{"id":f"{user}-{n}","ts":int(time.time()),"itemKey":"fsi-02-day-06:x:"+str(n%5),"modality":"reading","rating":2}]}
    t=time.time(); st,b,_,dt=s.put("fsi-02-day-06",state,version=ver,slide=n%20)
    d=gl.js(b) or {}
    if st==200: ver=d.get("version",ver)
    elif st==409:
        for r in s.sync()[1]:
            if r["lesson"]=="fsi-02-day-06": ver=r["version"]
    out.append(("save",t,st,dt)); n+=1
    time.sleep(max(0,2-(time.time()-t)))
json.dump(out,open(f"{W}/logs/victim-{tag}-{user}.json","w"))
bad=[o for o in out if o[2]!=200]
lat=sorted(o[3] for o in out)
print(user,tag,"requests",len(out),"non200",len(bad),"statuses",sorted(set(o[2] for o in bad)),"p50",round(lat[len(lat)//2],2),"p95",round(lat[int(len(lat)*.95)],2),"max",round(lat[-1],2))
