#!/usr/bin/env python3
"""W5.7 Phase E: SQLite message store, migration and access-control tests."""
import http.client, json, os, pathlib, shutil, signal, socket, sqlite3, ssl, subprocess, sys, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
K3 = pathlib.Path(os.environ.get("GLON_K3_ROOT", str(ROOT / "tests/support/glon-worlds-w5.7.3")))
APP = ROOT / "examples/glon-worlds-g3b/server.glon"
WEB = ROOT / "examples/glon-worlds-g3b/web/index.html"
CERT = ROOT / "tests/https-g1/.cert/server.pem"
GLON = pathlib.Path(os.environ.get("GLON_BIN", ROOT / "glon"))
LIBS = [str(ROOT / "modules/web.glon"), str(ROOT / "modules/json.glon")]
HOST = "127.0.0.1"; PORT = 8542
FAILS = []

def fail(m): print("FAIL:",m); FAILS.append(m)
def ok(m): print("PASS:",m)
def expect(l,c,d=""):
    if c: ok(l)
    else: fail(l+(" "+str(d) if d else ""))

def req(method,path,body=None,headers=None):
    c=http.client.HTTPSConnection(HOST,PORT,context=ssl._create_unverified_context(),timeout=20)
    try:
        c.request(method,path,body,headers or {}); r=c.getresponse(); return r.status,dict(r.getheaders()),r.read()
    finally: c.close()

def wait_port(timeout=25):
    end=time.time()+timeout
    while time.time()<end:
        try:
            s=socket.create_connection((HOST,PORT),timeout=.3); s.close(); return True
        except OSError: time.sleep(.05)
    return False

class Server:
    def __init__(self, io, log, app):
        self.out=open(log,"a+")
        self.p=subprocess.Popen([str(GLON),"--host-bridge", "native", "--http-tasks","--http-threads","3","--http-bind",HOST,"--http-cert",str(CERT),"--io-root",str(io),"--allow-file-read","--allow-file-write","--http-timeout-ms","30000","--http-max-body","4096"]+LIBS+[str(app)],cwd=str(ROOT),stdout=self.out,stderr=subprocess.STDOUT,text=True,start_new_session=True)
        if not wait_port():
            trace=pathlib.Path(self.out.name).read_text(); self.stop(); fail("server did not start: "+trace[-300:]); raise SystemExit(1)
    def stop(self):
        if self.p.poll() is None:
            try: os.killpg(self.p.pid,signal.SIGTERM); self.p.wait(timeout=8)
            except Exception:
                try: os.killpg(self.p.pid,signal.SIGKILL)
                except Exception: pass
        self.out.close()

class Client:
    def __init__(self,name):
        c=http.client.HTTPSConnection(HOST,PORT,context=ssl._create_unverified_context(),timeout=20)
        try:
            c.request("POST","/api/auth/login",json.dumps({"username":name,"password":"password123"}),{"Content-Type":"application/json"})
            r=c.getresponse(); b=r.read(); ck=r.getheader("Set-Cookie") or ""
        finally: c.close()
        if r.status!=200: raise SystemExit(f"login {name}: {r.status}")
        self.csrf=json.loads(b)["csrf"]
        tok=[x.strip()[len("gw_session="):] for x in ck.split(";") if x.strip().startswith("gw_session=")][0]
        self.cookie="gw_session="+tok
    def call(self,method,path,body=None,csrf=True):
        h={"Cookie":self.cookie,"Content-Type":"application/json"}
        if csrf: h["X-CSRF-Token"]=self.csrf
        return req(method,path,body,h)

def reg(name):
    return req("POST","/api/auth/register",json.dumps({"username":name,"password":"password123","display_name":name.title()}),{"Content-Type":"application/json"})[0]
def jb(r):
    st,_,b=r
    try: return st,json.loads(b)
    except ValueError: return st,None

def compact(i,group):
    text=f"{group} message {i}"
    obj={"id":i,"group":group,"author":"alice","text":text,"created_at":"2026-11-30T00:00:00Z","user_id":1,"legacy":True,"preview":None,"reply":None,"preview_pending":False,"youtube":None,"image":None,"html":f"<p>{text}</p>"}
    return json.dumps(obj,separators=(",",":"),ensure_ascii=False)

IMAGE="e"*32

def main():
    if not all(p.exists() for p in (GLON,CERT,APP,WEB)):
        fail("missing binary/cert/app"); return 1
    subprocess.run([str(ROOT/"tests/https-g1/make-cert.sh")],check=True,stdout=subprocess.DEVNULL)
    td=pathlib.Path(tempfile.mkdtemp(prefix="w57e-")); io=td/"io"; (io/"web").mkdir(parents=True)
    shutil.copyfile(WEB,io/"web/index.html"); shutil.copyfile(WEB.parent/"app.css",io/"web/app.css")
    app=td/"server.glon"; app.write_text(APP.read_text().replace("gw/port: 8443",f"gw/port: {PORT}"))
    log=td/"log"
    try:
        srv=Server(io,log,app)
        for n in ("alice","bob","carol"):
            expect(f"register {n}",reg(n) in (201,409))
        srv.stop()
        m=subprocess.run([sys.executable,str(K3/"scripts/w5.7-migrate.py"),"--io-root",str(io)],capture_output=True,text=True)
        expect("Phase A migration",m.returncode==0,m.stderr[-200:])
        (io/"media").mkdir(parents=True, exist_ok=True)
        (io/"media"/IMAGE).write_bytes(b"group-image")
        (io/"media"/(IMAGE+".meta")).write_text("image/png\n1\n1\n11\n")
        lines=[compact(i,"general" if i%2 else "team") for i in range(1,31)]
        (io/"messages.ndjson").write_text("\n".join(lines)+"\n")
        m=subprocess.run([sys.executable,str(K3/"scripts/w5.7e-messages.py"),"--io-root",str(io)],capture_output=True,text=True)
        expect("Phase E migration",m.returncode==0,m.stderr[-200:])
        con=sqlite3.connect(str(io/"users.db"))
        mv=con.execute("SELECT value FROM meta WHERE key='messages_migrated'").fetchone()
        con.close()
        expect("meta migration record",mv is not None and mv[0]=="w5.7e",mv)

        srv=Server(io,log,app)
        alice=Client("alice"); bob=Client("bob"); carol=Client("carol")
        st,d=jb(alice.call("POST","/api/groups",json.dumps({"action":"create","slug":"team","name":"Team"})))
        expect("create team",st==201,(st,d))
        st,_=jb(alice.call("POST","/api/groups",json.dumps({"action":"add","group":"team","username":"bob"})))
        expect("add bob",st==200,st)
        st,d=jb(bob.call("GET","/api/messages?group=general&latest=9"))
        expect("general page",st==200 and len(d["messages"])==9,(st,d and len(d.get("messages",[]))))
        expect("general page ascending",[m["id"] for m in d["messages"]]==sorted(m["id"] for m in d["messages"]),d["messages"])
        expect("general latest has_older",d.get("has_older") is True,d)
        st,d=jb(bob.call("GET","/api/messages?group=general&after=1&limit=9"))
        ids=[m["id"] for m in d["messages"]]
        expect("after page",st==200 and ids==[3,5,7,9,11,13,15,17,19],(st,ids))
        expect("after has_more",d.get("has_more") is True,d)
        st,d=jb(bob.call("GET","/api/messages?group=general&after=%d&limit=9"%d["next_after"]))
        expect("after continuation",st==200 and [m["id"] for m in d["messages"]]==[21,23,25,27,29],(st,d))
        expect("after end has_more",d.get("has_more") is False,d)
        st,d=jb(bob.call("GET","/api/messages?group=team&latest=9"))
        expect("team page",st==200 and all(m["group"]=="team" for m in d["messages"]),(st,d))
        st,_=jb(carol.call("GET","/api/messages?group=team&latest=9"))
        expect("non-member team page 404",st==404,st)
        st,_=jb(carol.call("GET","/api/messages?id=30"))
        expect("non-member id 404",st==404,st)
        st,d=jb(bob.call("GET","/api/messages?id=30"))
        expect("member id",st==200 and d["id"]==30,(st,d))
        st,_=jb(bob.call("POST","/api/messages",json.dumps({"text":"cross","group":"team","reply_to":1,"csrf":bob.csrf})))
        expect("cross-group reply rejected",st==400,st)
        st,d=jb(bob.call("POST","/api/messages",json.dumps({"text":"reply team","group":"team","reply_to":30,"csrf":bob.csrf})))
        expect("same-group reply",st==201 and d["reply"]["id"]==30,(st,d))
        st,d=jb(bob.call("POST","/api/messages",json.dumps({"text":"","group":"team","image":IMAGE,"csrf":bob.csrf})))
        expect("group image post",st==201 and d.get("image") is not None,(st,d))
        st,_,_=bob.call("GET","/media/"+IMAGE)
        expect("member media",st in (200,204),st)
        st,_,_=carol.call("GET","/media/"+IMAGE)
        expect("non-member media 404",st==404,st)
        st,_=jb(alice.call("POST","/api/groups",json.dumps({"action":"archive","slug":"team"})))
        expect("archive team",st==200,st)
        st,_=jb(bob.call("POST","/api/messages",json.dumps({"text":"late","group":"team","csrf":bob.csrf})))
        expect("archived post 409",st==409,st)
        st,d=jb(bob.call("GET","/api/messages?group=team&latest=9"))
        expect("archived page readable",st==200,st)
        st,_=jb(alice.call("POST","/api/groups",json.dumps({"action":"remove","group":"team","username":"bob"})))
        expect("remove bob",st==200,st)
        st,_=jb(bob.call("GET","/api/messages?group=team&latest=9"))
        expect("revoked page 404",st==404,st)
        st,_=jb(bob.call("GET","/api/messages?id=30"))
        expect("revoked id 404",st==404,st)
        st,_,_=bob.call("GET","/media/"+IMAGE)
        expect("revoked media 404",st==404,st)
        srv.stop()
        # restart persistence
        srv=Server(io,log,app); alice=Client("alice")
        st,d=jb(alice.call("GET","/api/messages?group=general&latest=9"))
        expect("restart persistence",st==200 and len(d["messages"])==9,(st,d))
        srv.stop()
        rb=pathlib.Path(tempfile.mkdtemp(prefix="w57e-rb-")); shutil.copytree(io,rb/"io")
        # rerun is safe and rebuilds from NDJSON
        m=subprocess.run([sys.executable,str(K3/"scripts/w5.7e-messages.py"),"--io-root",str(io)],capture_output=True,text=True)
        expect("migration rerun",m.returncode==0,m.stderr[-200:])
        con=sqlite3.connect(str(io/"users.db"))
        cnt=con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        con.close()
        expect("rerun count",cnt==30,cnt)

        # inconsistent states must not start
        def expect_start_failure(label, mutate):
            bad=pathlib.Path(tempfile.mkdtemp(prefix="w57e-state-"))
            shutil.copytree(io,bad/"io")
            con=sqlite3.connect(str(bad/"io/users.db")); mutate(con); con.commit(); con.close()
            app2=bad/"server.glon"; app2.write_text(APP.read_text().replace("gw/port: 8443","gw/port: 8547"))
            try:
                r=subprocess.run([str(GLON),"--http-tasks","--http-threads","2","--http-bind",HOST,"--http-cert",str(CERT),"--io-root",str(bad/"io"),"--allow-file-read","--allow-file-write","--http-timeout-ms","30000","--http-max-body","4096"]+LIBS+[str(app2)],cwd=str(ROOT),capture_output=True,text=True,timeout=5)
                expect(label,r.returncode!=0,r.returncode)
            except subprocess.TimeoutExpired:
                fail(label+" (server stayed up)")
            shutil.rmtree(bad,ignore_errors=True)
        expect_start_failure("missing meta rejected",lambda c: c.execute("DELETE FROM meta WHERE key='messages_migrated'"))
        expect_start_failure("missing table rejected",lambda c: c.execute("DROP TABLE messages"))
        expect_start_failure("missing index rejected",lambda c: c.execute("DROP INDEX messages_group_id"))

        # duplicate and malformed migration must fail before touching the DB
        bad=pathlib.Path(tempfile.mkdtemp(prefix="w57e-bad-")); (bad/"web").mkdir(); shutil.copyfile(io/"users.db",bad/"users.db")
        (bad/"messages.ndjson").write_text(compact(1,"general")+"\n"+compact(1,"general")+"\n")
        m=subprocess.run([sys.executable,str(K3/"scripts/w5.7e-messages.py"),"--io-root",str(bad)],capture_output=True,text=True)
        expect("duplicate id rejected",m.returncode!=0 and "duplicate" in (m.stdout+m.stderr).lower(),m.returncode)
        (bad/"messages.ndjson").write_text("{bad json\n")
        m=subprocess.run([sys.executable,str(K3/"scripts/w5.7e-messages.py"),"--io-root",str(bad)],capture_output=True,text=True)
        expect("malformed rejected",m.returncode!=0 and "malformed" in (m.stdout+m.stderr).lower(),m.returncode)
        shutil.rmtree(bad,ignore_errors=True)
        # rollback removes the marker/table by restoring the pre-migration DB
        rio=rb/"io"
        r=subprocess.run([sys.executable,str(K3/"scripts/w5.7e-messages.py"),"--io-root",str(rio),"--rollback"],capture_output=True,text=True)
        expect("rollback",r.returncode==0,r.stderr[-200:])
        expect("rollback removes legacy marker",not (rio/"messages.sqlite").exists())
        con=sqlite3.connect(str(rio/"users.db"))
        has=con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='messages'").fetchone()
        con.close()
        expect("rollback removes messages table",has is None)
        shutil.rmtree(rb,ignore_errors=True)
    finally:
        try: srv.stop()
        except Exception: pass
        shutil.rmtree(td,ignore_errors=True)
    if FAILS: print("W5.7E_STORAGE FAIL"); return 1
    print("W5.7E_STORAGE PASS"); return 0

if __name__=="__main__": sys.exit(main())
