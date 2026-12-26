#!/usr/bin/env python3
"""check-mistakes.py GLON WORK [LEAN] -- mistakes put into the translator in Glon on purpose, one at a time: does compare.py
notice?  WORK is the directory compare.py made (recipes).  With LEAN, a directory of ../s1-aot/lean-setup.sh, also what
prove-blocks.sh says of the file each one makes of the recipe glon.aot.  Lean knows nothing of the hash, and a
leader too few costs speed only, so it may accept some; compare.py must notice all."""
import concurrent.futures as cf, os, re, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); A = os.path.abspath(H + '/../s1-aot'); R = os.path.abspath(H + '/../..')
glon, work = (os.path.abspath(a) for a in sys.argv[1:3]); lean = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else None
MISTAKES = [
    ('a read from memory guarded the wrong way round', 'text.glon', '(!PLAIN(', '(PLAIN('),
    ('a fetch hands over with SP as after it', 'blocks.glon', 'put/held x put/text t-))) aot/hand-over a off', 'put/held x put/text t-))) aot/hand-over a aot/off'),
    ('how far a block pushes is not kept', 'text.glon', '[ aot/up: - 0 o ]', '[ aot/up: 0 ]'),
    ('no block starts after a store', 'blocks.glon', '[ free ] [ 0 ] [ none ] [ aot/lead after ]', '[ free ] [ 0 ] [ none ] [ none ]'),
    ('no guard for division by -1', 'blocks.glon', '[ = n -1 ]', '[ 0 ]'),
    ('a leader inside does not stop a block from being taken again', 'blocks.glon', 'either = i + aot/at stop [', 'either 1 ['),
    ('a jump is linked though there are two blocks', 'text.glon', '[ = 1 s/raw-at aot/there a ]', '[ <= 1 s/raw-at aot/there a ]'),
    ('the last cell of a block is not compared', 'blocks.glon', 's/raw-at aot/b-image b n\n', 's/raw-at aot/b-image b - n 1\n'),
    ('-2^31 written as a plain number', 'text.glon', '> b/clip aot/pool i -2147483648', '>= b/clip aot/pool i -2147483648'),
    ('one bit of a SHA-256 constant', 'write.glon', '1116352408', '1116352409'),
    ('a minus sign is lost', 'cells.glon', 'LIT 2 LIT 29491 !\n    BRANCH rn-loop\n  rn-digit', 'LIT 1 LIT 29491 !\n    BRANCH rn-loop\n  rn-digit'),
    ('a store over a held value is not seen', 'blocks.glon', 'either aot/hold [\n                        put/text t-hit', 'either 0 [\n                        put/text t-hit'),
    ('a store to SP does not end the block', 'blocks.glon', 'put/int after put/text t-); ] [ none ]\n            1', 'put/int after put/text t-); ] [ none ]\n            0'),
    ('the last instruction of the code is not one', 'blocks.glon', 'either > + a aot/size op aot/end', 'either >= + a aot/size op aot/end'),
    ('the first digits of the name are of the wrong word of the hash', 'write.glon', 'aot/hex sha/state 0', 'aot/hex sha/state 2'),
]


def one(m):
    what, file, old, new = m
    with tempfile.TemporaryDirectory() as d:
        for f in os.listdir(R):
            if f != 'experiments': os.symlink(R + '/' + f, d + '/' + f)
        os.mkdir(d + '/experiments'); E = d + '/experiments/s1-aot-glon'
        for f in 's1-aot', 's1-fast': os.symlink(R + '/experiments/' + f, d + '/experiments/' + f)
        shutil.copytree(H, E, ignore=shutil.ignore_patterns('__pycache__', 'results'))
        s = open(E + '/' + file).read()
        if s.count(old) != 1: sys.exit('no longer in %s once: %s' % (file, old))
        open(E + '/' + file, 'w').write(s.replace(old, new))
        p = subprocess.run([E + '/compare.py', glon, d + '/w', 'refused', 'strange', 'programs'], capture_output=True, text=True, env=dict(os.environ, FEW='1', JOBS='1'))
        noticed = bool(re.search(r', [1-9]\d* different', p.stdout)) and p.returncode == 1
        said = ''
        if lean:
            g, w = d + '/m.h', work + '/glon/'
            q = subprocess.run([E + '/translate-glon', g, '--evaluator', w + 'evaluator.txt', 'latex=' + w + 'latex.txt', 'deflate=' + w + 'deflate.txt'],
                               capture_output=True, text=True, env=dict(os.environ, GLON=glon))
            if q.returncode: said = 'makes no file of glon.aot'
            elif open(g, 'rb').read() == open(work + '/glon.right.h', 'rb').read(): said = 'glon.aot comes out right'
            else: said = 'Lean ' + ('accepts' if subprocess.run([A + '/prove-blocks.sh', lean, g], capture_output=True).returncode == 0 else 'refuses')
        return noticed, said


w = work + '/glon/'
subprocess.run([sys.executable, H + '/reference.py', work + '/glon.right.h', '--evaluator', w + 'evaluator.txt', 'latex=' + w + 'latex.txt', 'deflate=' + w + 'deflate.txt'], check=True, stdout=subprocess.DEVNULL)
if lean and subprocess.run([A + '/prove-blocks.sh', lean, work + '/glon.right.h'], capture_output=True).returncode: sys.exit('Lean refuses the right file')
missed = 0
with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
    for m, (noticed, said) in zip(MISTAKES, ex.map(one, MISTAKES)):
        missed += not noticed; print('%-8s %-62s %s' % ('noticed' if noticed else 'MISSED', m[0], said), flush=True)
print('%d mistakes, %d missed' % (len(MISTAKES), missed)); sys.exit(missed != 0)
