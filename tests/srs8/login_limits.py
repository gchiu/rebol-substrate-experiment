#!/usr/bin/env python3
"""SRS8 login-body evaluation.

The proposed 256-byte authentication cap is evaluated against every supported
legitimate form: username up to 64 bytes, password up to 128 bytes, every byte
percent-encoded.  It is too small, so the candidate keeps the 1,024-byte cap.

Set S8_HOST/S8_PORT and teacher/student Basic Auth to also create a disposable
account and perform the real login.
"""
import base64, json, os, ssl, http.client, urllib.parse

U = "a" * 64
P = "b" * 128
enc = lambda s: "".join("%%%02X" % b for b in s.encode())
BODY = "username=" + enc(U) + "&password=" + enc(P)
print(json.dumps({"worstCaseBodyBytes": len(BODY), "fits256": len(BODY) <= 256, "fits1024": len(BODY) <= 1024}, indent=1))

host = os.environ.get("S8_HOST")
if not host:
    raise SystemExit(0)
port = int(os.environ.get("S8_PORT", "9456"))
ctx = ssl._create_unverified_context()
stu = "Basic " + base64.b64encode((os.environ.get("S8_BASIC_USER", "canto") + ":" + os.environ.get("S8_BASIC_PASS", "test")).encode()).decode()
tea = "Basic " + base64.b64encode((os.environ.get("S8_TEACHER_USER", "teacher") + ":" + os.environ.get("S8_TEACHER_PASS", "test")).encode()).decode()

def req(path, method="GET", body=None, auth=stu):
    c = http.client.HTTPSConnection(host, port, context=ctx, timeout=30)
    h = {"Authorization": auth}
    data = body.encode() if isinstance(body, str) else body
    if data is not None: h["Content-Length"] = str(len(data))
    if body is not None: h["Content-Type"] = "application/x-www-form-urlencoded"
    c.request(method, path, body=data, headers=h)
    r = c.getresponse(); b = r.read().decode("utf-8", "replace"); c.close()
    return r.status, b

st, b = req("/api/teacher/hash", "POST", urllib.parse.urlencode({"password": P}), tea)
h = json.loads(b)
st, b = req("/api/teacher/students?username=" + U + "&display_name=Long+User", "POST",
            urllib.parse.urlencode({"salt": h["salt"], "hash": h["hash"]}), tea)
print("create", st)
print("login longest", req("/api/login", "POST", BODY)[0])
