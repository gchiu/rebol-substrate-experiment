# server-https with larger tables, for Glon Worlds with the MCP connector
# (examples/glon-worlds-mcp).  Only two numbers differ from server-https:
#   SITE_CAP   1,024 -> 1,280   the server alone uses all but a few of 1,024
#   GLOBAL_CAP   512 -> 1,024   the server alone uses all but about 30 of 512
# Build it with WORLDS_PROFILE=server-https-mcp ./scripts/worlds-build.sh
#
# The rest, and the comments below, are those of server-https.
#
# Application server with the HTTPS line's capacities (GLON-S1-CLAUDE-D1,
# HTTP-H3E, JSON-J1/J2 on experiment/glon-json-j2): code cap 20,480 (main
# return stack 4,096 -- the minimum), 512 globals, 2,048 symbols, loader
# 500,000.  PROVISIONAL on the core: those values were verified with the
# HTTPS line's task/HTTP/JSON code, which is not yet fully integrated here.
# GLON-C3 (Glon Worlds Native profile): SYM_CAP 1,024 -> 2,048.  The full W5.1
# application measured 687 symbols on C2 and 817 with GLON-VOCAB-1 lexical
# binding (+19%); SYM_CAP sizes host-side tables only, so M[] and the layout
# are unchanged.  CODE_CAP stays 20,480 (17,368 cells measured for the loaded
# W5.1 stack).
NAME=server-https-mcp
STATUS=provisional
MEM_CELLS=auto
CODE_CAP=20480
MANAGED_CELLS=1048576
WORKLIST=after-heap
WORKLIST_CELLS=40000
LOADER_CELLS=500000
TAIL_CELLS=1024
TASKS=3
TASK_CELLS=3400
TASK_DS_OFF=400
TASK_RS_OFF=3400
GLOBAL_CAP=1024
SYM_CAP=2048
# SITE-1 (GLON-VIEW-CORE-V1) function-site table.  GPK-1 R2: 640 -> 1,024,
# placed after the worklist (MEM_CELLS +1,024).  The deployed Glon Worlds W5.7
# load set (glon-lib, web, json, server.glon) takes 898 sites at parse time,
# the same on this core and on the deployed K3 build, whose server-https has
# 1,024 sites; with the fixed 640-site slot server.glon is refused
# (SITE_TABLE_FULL).  126 sites remain.
SITES=after-worklist
SITE_CAP=1280
