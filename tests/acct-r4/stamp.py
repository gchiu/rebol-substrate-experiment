import sys,time,collections
t0=time.monotonic(); last=t0; d=collections.defaultdict(list)
for line in sys.stdin:
    now=time.monotonic()
    if line.startswith('M '): d[line[2:].strip()].append((now-last)*1000)
    else: sys.stdout.write(line)
    last=now
print('TOTAL_S %.2f'%(last-t0))
for k,v in d.items():
    v.sort(); print('%-14s n=%4d median_ms=%8.1f p95_ms=%8.1f max_ms=%8.1f total_s=%6.2f'%(k,len(v),v[len(v)//2],v[int(len(v)*0.95)-1 if len(v)>1 else 0],v[-1],sum(v)/1000))
