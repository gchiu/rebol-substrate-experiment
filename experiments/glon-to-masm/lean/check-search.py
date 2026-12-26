#!/usr/bin/env python3
"""check-search.py GLON WORK HEADER [CELLS [SEED]] -- does the search for references look at the cells that Search.lean says?  WORK: of ../modules/replace.py (its
programs are used); HEADER: glon_profile.h of the build; LEAN_PATH has Search.olean.  A number in a slot is put in one cell, anywhere in the memory, and
g2m/held is asked before and after; then the cell gets back what it had.  In the main program, and in a task while another waits, one has ended, and
the main program waits.  Then all of the code is looked at after loadings: it must have no number in a slot, which the proof assumes."""
import os, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); UP = os.path.dirname(H); glon, work, header = map(os.path.abspath, sys.argv[1:4]); n = int(sys.argv[4]) if len(sys.argv) > 4 else 600; r = random.Random(int(sys.argv[5]) if len(sys.argv) > 5 else 1)
os.chdir(work); D = dict(re.findall(r'^#define (\w+) (\d+)L?$', open(header).read(), re.M)); N = {k: int(v) for k, v in re.findall(r'^notation "(\w+)" => \((\d+) : Nat\)', open(H + '/Search.lean').read(), re.M)}
same = {'dsEnd': 'R0S1_DS_INIT', 'heapEnd': 'R0S1_HEAP_BASE', 'places': 'SITE_PARENT_BASE', 'loader': 'R0S1_LOAD_BASE', 'arena': 'M1_ARENA_BASE', 'table': 'M1_TASK_TABLE', 'tasks': 'M1_MAX_TASKS', 'taskCells': 'M1_TASK_CELLS', 'taskDs': 'M1_DS_OFF', 'memory': 'GLON_PROFILE_MEM_CELLS'}
for a, b in same.items(): assert N[a] == int(D[b]), (a, b)
assert (N['rsEnd'], N['heap']) == (24576, 32768) and int(D['GC_WORKLIST']) == N['heapEnd'] and int(D['GC_WORKLIST_CAP']) <= N['places'] - N['heapEnd']
FILES = ['task-small.glon', UP + '/support.glon', UP + '/link.glon', 'modules-tasks.glon', 'words.glon', UP + '/modules/unpack.glon', 'one.glon', 'v1.glon', 'v2.glon', 'lhp.glon']
WORDS = '''g2m/slots 3 8192
object: func [ a ] [ o: 32768 next: + o g2m/number-at o loop/while [ <= next a ] [ o: next next: + o g2m/number-at o ] o ]
ask: func [ k a ] [ was: g2m/number-at a  g2m/put-number a + 48 + g2m/slots-at * k g2m/slot-size  n: g2m/held k  g2m/put-number a was  n ]
;; not a cell that is in use: the size, the flags and the counts of an object; of the runtime's own cells and of code only those that have 0
poke: func [ k a heap? ] [
    o: either heap? [ either < a g2m/number-at 3 [ object a ] [ 32768 ] ] [ 32768 ]
    either either heap? [ either < - a o 2 [ 0 ] [ either < - a o 16 [ 1 ] [ > - a o 17 ] ] ] [ either < a 32768 [ either < a 20480 [ = 0 g2m/number-at a ] [ either < a 24576 [ 1 ] [ = 0 g2m/number-at a ] ] ] [ 1 ] ] [
        before: g2m/held k  after: ask k a
        print 111111 print a print o print g2m/number-at o print g2m/number-at + o 1 print g2m/number-at + o 16 print g2m/number-at + o 17 print - after before
    ] [ print 333333 print a ]
]
world: func [ k ] [
    here: g2m/task-here  saved: either here [ 25012 ] [ 0 ]
    print 222222 print k print g2m/number-at + saved 1 print g2m/number-at + saved 2 print g2m/number-at 3 print g2m/number-at 25035 print g2m/slots-at print g2m/slot-count print g2m/slot-size
    loop/range 'j 0 3 [ print g2m/used j ]
    loop/range 't 0 3 [ print g2m/number-at + 2176864 * 16 t ]
    loop/range 't 0 3 [ from: either = here + 2166656 * 3400 t [ 0 ] [ + 2176856 * 16 t ]  print g2m/number-at + from 1 print g2m/number-at + from 2 ]
]
g2m/load v1 g2m/load v2 g2m/collect
'''


def regions():
    """addresses all over, and where one region ends and another begins"""
    out = []
    edges = [0, 20224, N['dsEnd'], N['rsEnd'], N['heap'], N['heapEnd'], N['places'], N['loader'], N['arena'], *(N['arena'] + 3400 * t + d for t in range(3) for d in (0, 400, 3400)), *(N['table'] + d for d in (0, 16, 32, 48, 80, 96, 112, 128, 536)), N['memory']]
    for a in edges: out += [x for x in (a - 1, a) if 0 <= x < N['memory']]
    spans = list(zip(edges, edges[1:]))
    while len(out) < n:
        a, b = r.choice([s for s in spans if s[0] < s[1]] + [(N['heap'], N['heap'] + 12000)] * 8 + [(N['loader'], N['loader'] + 190000)] * 8); out.append(r.randrange(a, b))
    r.shuffle(out); return out


def program(where, k, cells):
    go = '%s world %d' % (' '.join('poke %d %d %d' % (k, a, N['heap'] <= a < N['heapEnd']) for a in cells), k)
    steps = 'world %d\n' % k + '\n'.join('do [ poke %d %d %d ]' % (k, a, N['heap'] <= a < N['heapEnd']) for a in cells)
    if where == 'main': return '[\n%s\n%s\nnone ]' % (WORDS, steps)
    return '[\n%s\nspawn [ none ] spawn [ yield do [ %s ] ] spawn [ loop/repeat 5 [ + 1 yield ] ] run-tasks none ]' % (WORDS, steps)


def run(f):
    try: return subprocess.run(['stdbuf', '-oL', glon, *FILES, f], capture_output=True, text=True, errors='replace', timeout=10).stdout
    except subprocess.TimeoutExpired as e: return (e.stdout or b'').decode(errors='replace')


def look(job):
    """a program that puts something in a cell that is in use may end, or never end; then it goes on in a new one after that cell"""
    i, where, k, cells = job; got = []; lost = 0; f = 'poke%d.glon' % i
    while cells:
        open(f, 'w').write(program(where, k, cells)); out = run(f)
        x = [int(v) for v in re.findall(r'^(-?\d+)$', out, re.M)]; w = None; done = 0; j = 0
        while j < len(x):
            if x[j] == 222222 and len(x) >= j + 21: w = x[j + 1:j + 21]; j += 21
            elif x[j] == 111111 and len(x) >= j + 8: got.append((where, w, x[j + 1:j + 7], x[j + 7])); j += 8; done += 1
            elif x[j] == 333333 and len(x) >= j + 2: j += 2; done += 1; lost += 1
            else: break
        if w is None: sys.exit('no answer: ' + out[-300:])
        lost += done < len(cells); cells = cells[done + 1:]
    return got, lost


def main():
    cells = regions(); jobs = [(i, ('main', 'task')[i % 2], i // 2 % 3, cells[i::12]) for i in range(12)]; got = []; lost = 0
    with ThreadPoolExecutor(4) as pool:
        for g, l in pool.map(look, jobs): got += g; lost += l
    worlds = {}
    for where, w, cell, said in got: worlds.setdefault((where, tuple(w)), []).append((cell, said))
    bad = near = 0; count = {}
    for (where, w), some in worlds.items():
        text = ' '.join(map(str, w)) + '\n' + ''.join(' '.join(str(max(0, v)) for v in c) + '\n' for c, _ in some)
        model = subprocess.run(['lean', '--run', H + '/RunSearch.lean'], input=text, capture_output=True, text=True).stdout.split(); assert len(model) == len(some), model[:3]
        tops = [(w[1], 100), (w[2], 1500)] + [(w[14 + 2 * t + s], (100, 1500)[s]) for t in range(3) for s in range(2)]
        for (c, said), m in zip(some, model):
            # g2m/held itself has some of what is just below the tops of the stacks
            if any(c[0] == N['table'] + 16 * t + 8 for t in range(3)): near += 1; continue                     # says whether the task has ended
            if any(top - room <= c[0] < top + 8 for top, room in tops): near += 1; continue
            count[m] = count.get(m, 0) + 1
            if (said > 0) != (m == '1'): bad += 1; print('cell %d (object %d, %s): found %d times, the model says %s; in the %s, %s' % (c[0], c[1], c[2:], said, m, where, w))
    print('the search and its model: %d cells that both look at, %d that neither does, %d DIFFER; %d just below the top of a stack or a task\'s state, and %d in use were left out' % (count.get('1', 0), count.get('0', 0), bad, near, lost))
    # the code: no number of a slot
    text = '''[ %s  wrong: 0  low: g2m/slots-at  high: + low * g2m/slot-count g2m/slot-size
loop/repeat 6 [ g2m/load v1 g2m/load v2  a: 256  loop/while [ < a 20224 ] [ v: g2m/number-at a  either either < v low [ 0 ] [ < v high ] [ set 'wrong + wrong 1 ] [ none ]  a: + a 1 ] ] print wrong none ]''' % WORDS
    open('code.glon', 'w').write(text); code = re.findall(r'^(-?\d+)$', run('code.glon'), re.M)
    print('numbers of a slot in the code after 14 loadings: %s' % (code[-1] if code else 'no answer')); sys.exit(bad > 0 or code != ['0'])


main()
