#!/usr/bin/env python3
"""replay.py GLON DIR -- on another machine, such as Windows: the inputs compare.py kept in DIR (KEEP=DIR), given to the
translator in Glon and to translate.py here.  Both must give the file whose SHA-256 was kept, or refuse as it was refused."""
import glob, hashlib, json, os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); glon, D = (os.path.abspath(a) for a in sys.argv[1:3])
n = refused = bad = 0; sys.path.insert(0, H); from reference import fault
for case in sorted(glob.glob(D + '/*.json')):
    args, want, said = json.load(open(case)); n += 1; refused += want is None
    args = [a if isinstance(a, str) else a[0] + D.replace('\\', '/') + '/' + a[1] for a in args]
    with tempfile.TemporaryDirectory() as d:
        for who, cmd in ('Glon', [shutil.which('sh'), H + '/translate-glon']), ('Python', [sys.executable, H + '/reference.py']):
            out = d + '/' + who + '.h'
            p = subprocess.run([*cmd, out, *args], capture_output=True, text=True, env=dict(os.environ, GLON=glon))
            text = open(out, 'rb').read() if os.path.exists(out) else None; got = None if text is None else fault(text, True) or hashlib.sha256(text).hexdigest()
            if got != want or (p.returncode == 0) != (want is not None) or want and p.stdout != said:
                bad += 1; print('%s, %s: %s %s' % (os.path.basename(case), who, got, p.stderr[-300:]))
print('%d inputs, %d of them to be refused: %d results of %d not the same' % (n, refused, bad, 2 * n)); 
# compare.py wrote down which there are, and one that was lost must not go unnoticed
want = open(D + '/all.txt').read().split() if os.path.exists(D + '/all.txt') else []; have = sorted(os.path.basename(f) for f in glob.glob(D + '/*.json'))
if want != have: sys.exit('of %d inputs named in %s/all.txt %d are there' % (len(want), D, len(have)))
if not n - refused: sys.exit('nothing was compared: no input in %s that gives a file' % D)
sys.exit(bad != 0)
