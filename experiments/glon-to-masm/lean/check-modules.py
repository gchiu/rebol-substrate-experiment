#!/usr/bin/env python3
"""check-modules.py GLON COUNT SEED -- random sequences of what can be done with modules, by the model of Modules.lean (RunModules.lean; LEAN_PATH has
Modules.olean) and by modules.glon itself: after each step both must have the same modules in the same places, as many open units, and as many closings."""
import os, random, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); glon, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); r = random.Random(seed)
WORDS = '''[
closings: 0
g2m/pick-only: :g2m/pick
g2m/pick: func [ table f ] [ either = none :f [ set 'closings + closings 1 ] [ none ]  g2m/pick-only table :f ]
do-load: func [ name cells ] [ g2m/module name cells  g2m/ready g2m/unit 1 [ ] [ ] [ ] [ ] ]
do-unload: func [ name ] [ either = none g2m/record name [ g2m/sweep ] [ g2m/unload name ] ]
do-fail: func [ name ] [ m: g2m/record name  either = none m [ none ] [ either = none block-at m 4 [ none ] [ g2m/put-number + 2 g2m/at block-at m 4 1 ] ] ]
length: func [ l ] [ n: 0 loop/while [ = 0 = l none ] [ n: + n 1 l: block-at l 0 ] n ]
tell: func [ ] [ m: g2m/modules loop/while [ = 0 = m none ] [ print - block-at m 2 g2m/arena print block-at m 3 m: block-at m 0 ] print length g2m/units print closings print -1 ]
none
]'''
DO = ["do-load 'm%d %d", "g2m/module 'm%d %d", "do-unload 'm%d ;;%d", 'g2m/sweep ;;%d %d', "do-fail 'm%d ;;%d", "set 'g2m/leaving + g2m/leaving 1 ;;%d %d", "either g2m/leaving [ set 'g2m/leaving - g2m/leaving 1 ] [ none ] ;;%d %d"]
runs = []
for _ in range(count):
    ops = []
    for _ in range(r.randint(5, 25)): ops.append((r.choices(range(7), (8, 1, 4, 2, 2, 3, 4))[0], r.randint(1, 5), r.choice([17, 100, 312, 500, 900, 1148, 2380, 2381])))
    runs.append(ops)
model = subprocess.run(['lean', '--run', H + '/RunModules.lean'], input=''.join(' '.join('%d %d %d' % o for o in ops) + '\n' for ops in runs), capture_output=True, text=True); assert model.returncode == 0, model.stderr + model.stdout[-300:]
model = [m.strip('\n').split('\n') for m in model.stdout.split('.\n')[:-1]]; assert len(model) == count; bad = steps = closings = 0
with tempfile.TemporaryDirectory() as d:
    open(d + '/words.glon', 'w').write(WORDS)
    for ops, want in zip(runs, model):
        open(d + '/go.glon', 'w').write('[\n' + ''.join('judge [ %s\n ]\ntell\n' % (DO[k] % (n, c)) for k, n, c in ops) + 'none\n]\n')
        p = subprocess.run([glon, UP + '/support.glon', UP + '/link.glon', UP + '/modules/modules.glon', d + '/words.glon', d + '/go.glon'], capture_output=True, text=True)
        got = ' '.join(x for x in p.stdout.split() if x.lstrip('-').isdigit()).split(' -1'); got = [g.strip() for g in got[:-1]]; steps += len(want); closings += int(want[-1].split()[-1])
        if got != want:
            bad += 1
            if bad < 4: i = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want))); print('step', i, ops[:i + 1], 'modules.glon', got[i:i + 1], 'model', want[i:i + 1], p.stderr[-200:])
print('modules.glon and its model: %d sequences, %d steps, %d closings, %d differ' % (count, steps, closings, bad)); sys.exit(bad > 0)
