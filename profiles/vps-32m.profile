# VPS application profile for the Glon Languages accounts service (ACCT-R4).
#
# Target: one 30-student classroom service on a 2 GB VPS, about 100 MiB total
# process memory under normal operation.  This profile deliberately spends
# memory instead of optimising code cells or auxiliary capacities.
#
# The frozen S1 memory map fixes the main return-stack top at 24,576 and the
# fixed runtime-state region at [24,576,32,768).  A code cap of 17,408 leaves
# 7,168 cells for the main return stack, the same stack size that carried the
# server build and the W5.1 application line.  The application needs only a
# few thousand code cells; a 1 MiB code region would require a separate
# memory-map relocation and is not used here.  This profile deliberately
# enlarges heap and auxiliary capacities rather than optimising code cells:
#
#   managed heap   4,194,304 cells = 32 MiB at 8 bytes/cell
#   worklist         131,072 entries (>= managed/32)
#   loader         2,000,000 cells (about 16 MiB)
#   globals            2,048
#   symbols            4,096
#   function sites     4,096
#   tasks                  3 x 3,400 cells
#
# MEM_CELLS is derived: 6,374,000 cells (about 48.6 MiB of M[]; RSS is measured,
# not inferred).
NAME=vps-32m
STATUS=provisional
MEM_CELLS=auto
CODE_CAP=17408
MANAGED_CELLS=4194304
WORKLIST=after-heap
WORKLIST_CELLS=131072
LOADER_CELLS=2000000
TAIL_CELLS=1024
TASKS=3
TASK_CELLS=3400
TASK_DS_OFF=400
TASK_RS_OFF=3400
GLOBAL_CAP=2048
SYM_CAP=4096
SITES=after-worklist
SITE_CAP=4096
