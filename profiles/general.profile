# profiles/general.profile -- GPK-2 P1: a general-purpose scripting profile
# (docs/design/GPK-2-STANDARD-PROFILE.md; capacities approved 2026-12-04).
#
# For Glon Standard-style scripts: the text and collection libraries (strings-
# ext, case, block, list, strings-text, numbers), file I/O, loops and JSON.
# They need about 3,708 code cells beyond the runtime and about 27,600 loader
# cells: more than the 64K map's 14,800-cell loader holds, and more code than
# the 17,408-code profiles leave room for (243 free).  This profile is not
# tied to any capability: selection stays independent of memory.
#
#   code       CODE_CAP 18,432: code limit 18,176 (4,975 free with the runtime
#              alone; about 1,267 after the Standard set).  The main return
#              stack is 24,576 - 18,432 = 6,144 cells: about 62 levels of
#              lim/sum recursion (GLON-VIEW-CORE-CODECAP variants), below
#              C2's 70-level floor; Standard's loop/ words iterate at
#              constant depth.
#   heap       1,048,576 managed cells (JSON documents, lists), worklist
#              40,000 (>= managed / 32), as large and server.
#   loader     200,000 cells, as large (the Standard set uses about 29,400).
#   names      1,024 globals, 2,048 symbols (SYM_CAP >= GLOBAL_CAP); 1,024
#              function sites after the worklist.
#   tasks      3 slots of 3,400 cells, as every tasked profile; they do not
#              enable the task capability (MODULES=task is a separate choice).
#
# MEM_CELLS is derived: 1,334,128 cells.  RS_INIT (24,576) and HEAP_BASE
# (32,768) stay frozen; scripts/glon-profile.sh checks the layout.
NAME=general
STATUS=provisional
MEM_CELLS=auto
CODE_CAP=18432
MANAGED_CELLS=1048576
WORKLIST=after-heap
WORKLIST_CELLS=40000
LOADER_CELLS=200000
TAIL_CELLS=1024
TASKS=3
TASK_CELLS=3400
TASK_DS_OFF=400
TASK_RS_OFF=3400
GLOBAL_CAP=1024
SYM_CAP=2048
SITES=after-worklist
SITE_CAP=1024
