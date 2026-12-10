"""32 concurrent clients alternate /big and /ok against httpserver.glon (tests/runtime-http-containment) on 127.0.0.1:9460.
usage: http_hammer.py REQUESTS_PER_CLIENT"""
import http.client, ssl, sys, threading, time, collections
ctx = ssl._create_unverified_context(); res = collections.Counter(); lat = []
def one(path):
    t = time.time()
    try:
        c = http.client.HTTPSConnection("127.0.0.1", 9460, context=ctx, timeout=30); c.request("GET", path); r = c.getresponse(); r.read(); st = r.status; c.close()
    except Exception as e:
        st = "exc"
    res[(path, st)] += 1; lat.append(time.time() - t)
def worker(k, n):
    for i in range(n): one("/big" if (i + k) % 2 else "/ok")
th = [threading.Thread(target=worker, args=(k, int(sys.argv[1]))) for k in range(32)]
t0 = time.time(); [x.start() for x in th]; [x.join() for x in th]
lat.sort(); print(dict(res), "p95 %.3f max %.3f" % (lat[int(len(lat) * .95)], lat[-1]), "wall %.1f" % (time.time() - t0))
