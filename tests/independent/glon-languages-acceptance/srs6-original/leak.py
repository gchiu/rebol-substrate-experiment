# Exercise SQLite error paths in batches; after each batch, check a normal student can still log in and save.
import sys, json, time, urllib.parse
sys.path.insert(0, sys.argv[1]+"/t"); import gl
W=sys.argv[1]; kind=sys.argv[2]; total=int(sys.argv[3]); acc=json.load(open(W+"/t/accounts.json")); FORM={"Content-Type":"application/x-www-form-urlencoded"}
def canary():
    v=gl.Student("s6vic2",acc["s6vic2"]); st,b,_=v.login()
    if st!=200: return ("login",st,b[:80])
    st,rows=v.sync()
    if st!=200: return ("sync",st)
    vv=max([r["version"] for r in rows if r["lesson"]=="fsi-02-day-05"] or [0])
    st,b,_,_=v.put("fsi-02-day-05",{"items":{},"history":[]},version=vv)
    return ("ok",) if st==200 else ("save",st,b[:80])
print("canary before:",canary(),flush=True)
sent=0; codes={}
while sent<total:
    for _ in range(5):
        if kind=="dup": st=gl.req("POST","/api/teacher/students?username=s6vic1&display_name=x","salt="+"a"*32+"&hash="+"b"*64,FORM,basic=gl.TEACHER)
        else: st=gl.req("POST","/api/login",urllib.parse.urlencode({"username":"u"*8300,"password":"whatever123"}),FORM)
        codes[(st[0],st[1][:50])]=codes.get((st[0],st[1][:50]),0)+1; sent+=1
    c=canary(); print(sent,"sent; canary:",c,flush=True)
    if c[0]!="ok": break
print({f"{k[0]} {k[1].decode('utf8','replace')}":v for k,v in codes.items()})
