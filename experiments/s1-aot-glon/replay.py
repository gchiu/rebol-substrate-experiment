#!/usr/bin/env python3
"""replay.py GLON DIR -- on another machine, such as Windows: the inputs compare.py kept in DIR (KEEP=DIR), given to the
translator in Glon and to translate.py here.  Both must give the file whose SHA-256 was kept, or refuse as it was refused."""
import glob, hashlib, json, os, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); glon, D = (os.path.abspath(a) for a in sys.argv[1:3])
n = refused = bad = 0
for case in sorted(glob.glob(D + '/*.json')):
    args, want, said = json.load(open(case)); n += 1; refused += want is None
    args = [a if isinstance(a, str) else a[0] + D.replace('\\', '/') + '/' + a[1] for a in args]
    with tempfile.TemporaryDirectory() as d:
        for who, cmd in ('Glon', [shutil.which('sh'), H + '/translate-glon']), ('Python', [sys.executable, H + '/reference.py']):
            out = d + '/' + who + '.h'
            p = subprocess.run([*cmd, out, *args], capture_output=True, text=True, env=dict(os.environ, GLON=glon))
            got = hashlib.sha256(open(out, 'rb').read()).hexdigest() if os.path.exists(out) else None
            if got != want or (p.returncode == 0) != (want is not None) or want and p.stdout != said:
                bad += 1; print('%s, %s: %s %s' % (os.path.basename(case), who, got, p.stderr[-300:]))
print('%d inputs, %d of them to be refused: %d results of %d not the same' % (n, refused, bad, 2 * n)); sys.exit(bad != 0)
