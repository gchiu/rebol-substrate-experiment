"""API checks for TEACHER-PROGRESS-02 on a seeded candidate.
Expected counts are read from the server (?status=all), so extra test accounts don't break it.
usage: apitest.py   (environment: see tpcfg.py)"""
import sys,os,ssl,json,base64,urllib.request,urllib.parse,time,threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tpcfg
auth="Basic "+base64.b64encode(("%s:%s"%tpcfg.TEACHER).encode()).decode()
ctx=ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
B=tpcfg.BASE; res=[]
def call(path,headers=None,method="GET"):
    h={"Authorization":auth}; h.update(headers or {})
    r=urllib.request.Request(B+path,headers=h,method=method); t=time.perf_counter()
    try:
        with urllib.request.urlopen(r,context=ctx,timeout=60) as x: body=x.read(); s=x.status; ct=x.headers.get("Content-Type","")
    except urllib.error.HTTPError as e: body=e.read(); s=e.code; ct=e.headers.get("Content-Type","")
    return s,ct,body,time.perf_counter()-t
def check(name,ok,detail=""):
    res.append(ok); print(("PASS " if ok else "FAIL ")+name+(" — "+detail if detail else ""))
s0,ct0,b0,t0=call("/api/teacher/students?status=all"); every=json.loads(b0)["students"]
TOTAL=len(every); ACTIVE=sum(1 for x in every if x["status"]=="active"); INACTIVE=TOTAL-ACTIVE
print("candidate holds %d accounts, %d active"%(TOTAL,ACTIVE))
s,ct,b,t=call("/api/teacher/students"); d=json.loads(b)
check("default list is active only", s==200 and d["filter"]=="active" and len(d["students"])==ACTIVE and all(x["status"]=="active" for x in d["students"]), "%d rows %.2fs"%(len(d["students"]),t))
check("counts reported", d["total"]==TOTAL and d["active"]==ACTIVE)
s,ct,b,t=call("/api/teacher/students?status=active"); d=json.loads(b); check("explicit active", len(d["students"])==ACTIVE)
s,ct,b,t=call("/api/teacher/students?status=inactive"); d=json.loads(b)
check("inactive on request", s==200 and len(d["students"])==INACTIVE and not any(x["status"]=="active" for x in d["students"]), "%d rows %.2fs"%(len(d["students"]),t))
s,ct,b,t=call("/api/teacher/students?status=all"); d=json.loads(b); check("all on request", s==200 and len(d["students"])==TOTAL, "%.2fs"%t)
s,ct,b,t=call("/api/teacher/students?status=bogus"); check("invalid status rejected", s==400 and "json" in ct, b.decode()[:60])
s,ct,b,t=call("/api/teacher/students?"+urllib.parse.urlencode({"status":"active' OR 1=1 --"})); check("injection text rejected", s==400)
s,ct,b,t=call("/api/teacher/progress"); d=json.loads(b); check("progress active only", s==200 and len(d["students"])==ACTIVE, "%.2fs"%t)
times=[call("/api/teacher/students")[3] for _ in range(5)]; check("default list fast", max(times)<1.0, "max %.2fs"%max(times))
out={}
def run(k,p): out[k]=call(p)
th=[threading.Thread(target=run,args=("list","/api/teacher/students")),threading.Thread(target=run,args=("prog","/api/teacher/progress"))]
[x.start() for x in th]; [x.join() for x in th]
check("concurrent default list + progress", out["list"][0]==200 and out["prog"][0]==200 and max(out["list"][3],out["prog"][3])<1.5, "list %.2fs progress %.2fs"%(out["list"][3],out["prog"][3]))
r=urllib.request.Request(B+"/api/teacher/students")
try: urllib.request.urlopen(r,context=ctx,timeout=30); s=200
except urllib.error.HTTPError as e: s=e.code
check("no teacher login -> 401", s==401)
s,ct,b,t=call("/api/teacher/students",{"Authorization":"Basic "+base64.b64encode(b"teacher:wrong").decode(),"X-Glon-Teacher":"1"})
check("wrong teacher password + forged header -> 401", s==401)
print("RESULT %d/%d"%(sum(res),len(res)))
sys.exit(0 if all(res) else 1)
