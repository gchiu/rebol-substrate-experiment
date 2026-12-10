# Malformed/oversized traffic from one account (and anonymous logins) for a duration.
import sys, json, time, random, urllib.parse
sys.path.insert(0, sys.argv[1]+"/t"); import gl
W=sys.argv[1]; dur=float(sys.argv[2]); tag=sys.argv[3]; maxuser=int(sys.argv[4]) if len(sys.argv)>4 else 4000
acc=json.load(open(W+"/t/accounts.json")); s=gl.Student("s6x4",acc["s6x4"]); s.login()
rnd=random.Random(7); out=[]
FORM={"Content-Type":"application/x-www-form-urlencoded"}
def login(body): return gl.req("POST","/api/login",body,FORM)
cases={
 "login-bad-pct": lambda: login("username=%zz%&password=%G1"),
 "login-trunc-pct": lambda: login("username=abc%4&password=x%"),
 "login-long-pw": lambda: login(urllib.parse.urlencode({"username":"nosuch"+str(rnd.randint(1,9999)),"password":"p"*rnd.choice([30,64,128,500,2000])})),
 "login-long-user": lambda: login(urllib.parse.urlencode({"username":"u"*rnd.choice([70,300,1000,maxuser]),"password":"whatever123"})),
 "login-pct-user": lambda: login("username="+"%41"*rnd.choice([100,500,1000])+"&password=xx%20yy"),
 "login-many-fields": lambda: login("&".join(f"f{i}=v{i}" for i in range(rnd.choice([50,400])))+"&username=a&password=b"),
 "login-binary": lambda: login(bytes(rnd.randrange(256) for _ in range(300))),
 "save-bad-utf8": lambda: s.put("fsi-01-day-01",None,raw=b'{"items":{},"history":[],"x":"\xff\xfe\xc0\xaf"}'),
 "save-overlong-utf8": lambda: s.put("fsi-01-day-01",None,raw=b'{"items":{},"history":["\xe0\x80\xaf"]}'),
 "save-bad-json": lambda: s.put("fsi-01-day-01",None,raw='{"items":{,"history":['),
 "save-wrong-types": lambda: s.put("fsi-01-day-01",None,raw='{"items":[],"history":{}}'),
 "save-unknown-key": lambda: s.put("fsi-01-day-01",None,raw='{"items":{},"history":[],"evil":1}'),
 "save-foreign-key": lambda: s.put("fsi-01-day-01",{"items":{"fsi-09-day-09:x:1":{"reading":{"interval":1,"ease100":250,"reps":1,"due":1,"lapses":0}}},"history":[]}),
 "save-8193": lambda: s.put("fsi-01-day-01",None,raw='{"items":{},"history":[],"prefs":{"p":"'+"a"*8160+'"}}'),
 "save-60k": lambda: s.put("fsi-01-day-01",None,raw='{"items":{},"history":[],"prefs":{"p":"'+"a"*60000+'"}}'),
 "save-bad-course": lambda: s.put("fsi-01-day-01",{"items":{},"history":[]},course="../x"),
 "save-bad-lesson": lambda: s.put("../../etc",{"items":{},"history":[]}),
 "save-long-lesson": lambda: s.put("l"*rnd.choice([97,500,3000]),{"items":{},"history":[]}),
 "save-pct-lesson": lambda: gl.req("PUT","/api/lesson?lesson="+"%41"*800+"&version=0",'{"items":{},"history":[]}',s.H({"Content-Type":"application/json"})),
 "save-neg": lambda: s.put("fsi-01-day-01",{"items":{},"history":[]},slide=-5),
 "save-no-csrf": lambda: gl.req("PUT","/api/lesson?lesson=fsi-01-day-01&version=0",'{"items":{},"history":[]}',{"Cookie":s.cookie,"Content-Type":"application/json"}),
 "sync-long-after": lambda: gl.req("GET","/api/sync?after="+"z"*3000,None,s.H()),
 "teacher-forged": lambda: gl.req("GET","/api/teacher/progress",None,{"X-Glon-Teacher":"1"}),
}
end=time.time()+dur
while time.time()<end:
    name=rnd.choice(list(cases)); t=time.time(); r=cases[name]()
    out.append((name,t,r[0],r[-1] if not isinstance(r[-1],(bytes,dict)) else time.time()-t, (r[1][:80].decode('utf8','replace') if isinstance(r[1],bytes) else "")))
    time.sleep(rnd.uniform(0.2,0.8))
json.dump(out,open(f"{W}/logs/hostile-{tag}.json","w"))
from collections import defaultdict
agg=defaultdict(lambda: defaultdict(int))
for n,t,st,dt,b in out: agg[n][st]+=1
for n in sorted(agg): print(f"  {n:20s} {dict(agg[n])}")
print("hostile",tag,"requests",len(out),"5xx/-1:",sum(1 for o in out if o[2]>=500 or o[2]<0))
