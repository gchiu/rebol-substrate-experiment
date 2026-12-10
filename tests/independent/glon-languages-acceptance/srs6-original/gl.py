import os
# Minimal client for Glon Languages staging (through Caddy :9456).
import http.client, ssl, json, base64, urllib.parse, time
HOST=os.environ["GLA_HOST"]; PORT=int(os.environ.get("GLA_PORT","443"))   # credentials and host removed before commit; set the GLA_* variables
CTX=ssl._create_unverified_context()
def auth(u,p): return "Basic "+base64.b64encode(f"{u}:{p}".encode()).decode()
STUDENT=auth(os.environ["GLA_SITE_USER"],os.environ["GLA_SITE_PASS"]); TEACHER=auth(os.environ["GLA_TEACHER_USER"],os.environ["GLA_TEACHER_PASS"])
def req(method, path, body=None, headers=None, basic=STUDENT, timeout=60):
    h={"Authorization":basic}
    if headers: h.update(headers)
    if isinstance(body,str): body=body.encode()
    t=time.time()
    c=http.client.HTTPSConnection(HOST,PORT,context=CTX,timeout=timeout)
    try:
        c.request(method,path,body=body,headers=h)
        r=c.getresponse(); data=r.read()
        return r.status, data, dict((k.lower(),v) for k,v in r.getheaders()), time.time()-t
    except Exception as e:
        return -1, str(e).encode(), {}, time.time()-t
    finally: c.close()
def js(b):
    try: return json.loads(b)
    except Exception: return None
def create_student(username, password, display=None):
    st,b,_,_=req("POST","/api/teacher/hash",urllib.parse.urlencode({"password":password}),{"Content-Type":"application/x-www-form-urlencoded"},basic=TEACHER)
    if st!=200: return st,b
    d=js(b)
    q=urllib.parse.urlencode({"username":username,"display_name":display or username})
    st,b,_,_=req("POST","/api/teacher/students?"+q,urllib.parse.urlencode({"salt":d["salt"],"hash":d["hash"]}),{"Content-Type":"application/x-www-form-urlencoded"},basic=TEACHER)
    return st,b
class Student:
    def __init__(s,u,p): s.u=u; s.p=p; s.cookie=None; s.csrf=None
    def login(s, body=None):
        st,b,h,dt=req("POST","/api/login",body if body is not None else urllib.parse.urlencode({"username":s.u,"password":s.p}),{"Content-Type":"application/x-www-form-urlencoded"})
        if st==200:
            s.cookie=h.get("set-cookie","").split(";")[0]; s.csrf=js(b).get("csrf")
        return st,b,dt
    def H(s,extra=None):
        h={"Cookie":s.cookie or "", "X-CSRF-Token":s.csrf or ""}
        if extra: h.update(extra)
        return h
    def put(s, lesson, state, version=0, course="cantonese-foundations", started=1, completed=0, slide=0, raw=None):
        q=urllib.parse.urlencode({"lesson":lesson,"course":course,"started":started,"completed":completed,"slide":slide,"version":version})
        body=raw if raw is not None else json.dumps(state)
        return req("PUT","/api/lesson?"+q,body,s.H({"Content-Type":"application/json"}))
    def sync(s, course="cantonese-foundations"):
        rows=[]; after=""
        while True:
            st,b,_,_=req("GET","/api/sync?after="+urllib.parse.quote(after)+"&course="+course,None,s.H())
            if st!=200: return st,rows
            d=js(b); rows+=d.get("rows",[])
            if d.get("done") or not d.get("next"): return 200,rows
            after=d["next"]
