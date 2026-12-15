#!/usr/bin/env python3
"""SQLite -> file -> SQLite continuation through the host pumps."""
import os, pathlib, sqlite3, subprocess, sys, tempfile, shutil
ROOT=pathlib.Path(__file__).resolve().parents[2]
GLON=ROOT/'glon'
def main():
    if not GLON.exists():
        print('FAIL: glon not built'); return 1
    td=pathlib.Path(tempfile.mkdtemp(prefix='io-cont-'))
    try:
        (td/'data.txt').write_text('hello file\n')
        c=sqlite3.connect(td/'test.db')
        c.execute('create table t(x)')
        c.executemany('insert into t values(?)',[(1,),(2,),(3,)])
        c.commit(); c.close()
        p=subprocess.run([str(GLON),'--io-root',str(td),'--allow-file-read',
                          '--allow-file-write','--io-report',
                          str(ROOT/'modules/file.glon'),str(ROOT/'modules/sqlite.glon'),
                          str(ROOT/'tests/io-continuation/continuation.glon')],
                         cwd=str(ROOT),capture_output=True,text=True,timeout=30)
        out=[x for x in p.stdout.strip().splitlines() if x and not x.startswith('#')]; err=p.stderr
        print('stdout:',out)
        print('stderr:',err.strip())
        if p.returncode!=0:
            print('FAIL: exit',p.returncode); return 1
        if out!=[ '1','hello file','2','82','3','hello file','90' ]:
            print('FAIL: unexpected continuation sequence'); return 1
        if 'handles_open=0 cleanup_closed=0 close_failed=0' not in err:
            print('FAIL: file handles not released'); return 1
        print('PASS: sqlite -> file -> sqlite continuation, failure path and cleanup')
        return 0
    finally:
        shutil.rmtree(td,ignore_errors=True)
if __name__=='__main__': sys.exit(main())
