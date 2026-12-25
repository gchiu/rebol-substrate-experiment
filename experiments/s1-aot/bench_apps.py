#!/usr/bin/env python3
"""bench_apps.py BIN ROOT [ROUNDS [KIND...]] -- the programs of ../s1-fast/bench_apps.py on every backend
that build_apps.sh made.  One at a time, in turn; the best of ROUNDS.  What a program
prints must be the same on all, times apart.  ONLY=WORD in the environment: the rows with that word."""
import os, sys
rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 3
kinds = sys.argv[4:] or ['frozen', 'fast', 'evaluator', 'package']
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 's1-fast'))
import bench_apps as B
bad = 0
print('%-30s' % 'best of %d, milliseconds' % rounds + ''.join('%11s' % k for k in kinds) + '   %s/%s  same output' % (kinds[0], kinds[-1]))
for what, f in B.rows:
    if os.environ.get('ONLY', '') not in what: continue
    best, out = {}, {}
    for _ in range(rounds):
        for k in kinds:
            t, text = f(k)
            best[k] = min(best.get(k, 1e30), t); out.setdefault(k, []).append(text)
    same = all(o == out[kinds[0]][0] for v in out.values() for o in v); bad += not same
    print('%-30s' % what + ''.join('%11.1f' % best[k] for k in kinds) + '   %7.1f  %s' % (best[kinds[0]] / best[kinds[-1]], 'yes' if same else 'NO'), flush=True)
sys.exit(bad != 0)
