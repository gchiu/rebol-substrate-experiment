"""Generate a Glon program for SQLite reply containment tests.

usage: gen.py OUT REPEAT FRAG_N FRAG_LEN QUERY...

First FRAG_N single-string rows of FRAG_LEN characters are fetched; every other one
is kept alive in a chain (fragmenting the non-moving heap), the rest dropped.
Then each QUERY is prepared, stepped and finalized REPEAT times.  Output per step:
  Q <index> ROW <length of column 0>    or    Q <index> ERR
then ALL-DONE.  Notes: string literals inside a block need `reduce`; `length` is
the STRING! length word, so the query count is emitted as a constant.
"""
import sys

out, rep, fn, fl = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
queries = sys.argv[5:]
lit = " ".join('"%s"' % q.replace('"', '\\"') for q in queries)
nq = len(queries)
half = (fl + 1) // 2
open(out, "w").write(f"""[
zqs: reduce [ {lit} ]
zkeep: none
zdrop: none
zrun: func [db i r] [
  either = i {nq} [ s/print "ALL-DONE" sqlite/close db func [c] [ none ] func [e] [ none ] ] [
    either = r 0 [ zrun db + i 1 {rep} ] [
      sqlite/prepare db block-at zqs i
        func [st] [
          sqlite/step st
            func [row] [ s/print "Q" print i s/print "ROW" print s/length block-at row 0
                         sqlite/finalize st func [f] [ zrun db i - r 1 ] func [e] [ s/print "FIN-ERR" ] ]
            func [e] [ s/print "Q" print i s/print "ERR"
                       sqlite/finalize st func [f] [ zrun db i - r 1 ] func [e2] [ s/print "FIN-ERR" ] ]
        ]
        func [e] [ s/print "PREP-ERR" ]
    ]
  ]
]
zfrag: func [db n] [
  either = n 0 [ s/print "FRAG-DONE" zrun db 0 {rep} ] [
    sqlite/prepare db "SELECT substr(hex(zeroblob({half})),1,{fl})"
      func [st] [ sqlite/step st
        func [row] [ either = 0 - n * 2 / n 2 [ zkeep: reduce [ block-at row 0 zkeep ] ] [ zdrop: block-at row 0 ]
                     sqlite/finalize st func [f] [ zfrag db - n 1 ] func [e] [ s/print "FIN-ERR" ] ]
        func [e] [ s/print "FRAG-ERR" ] ]
      func [e] [ s/print "PREP-ERR" ]
  ]
]
sqlite/open "b.db" func [db] [ zfrag db {fn} ] func [e] [ s/print "OPEN-ERR" ]
]
""")
