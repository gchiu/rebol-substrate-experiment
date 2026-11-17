G6N.2 — door collision/LOS broadphase test build

Run:
  run-g6n2.bat

G6N.2 adds a conservative static union AABB over the seven door portals before
the unchanged exact door collision/LOS leaf tests. It rejects unrelated queries
outside the door field. Closed, partially open and fully open leaves retain
their exact geometry.

Controls are unchanged from G6N.1. The broadphase can be disabled for
comparison with:

  doom.exe --g6n-no-door-broadphase

The headless/GL verification is:

  doom.exe --g6n-door-test
  doom.exe --g6n-door-test --g6n-no-door-broadphase

Reports:
  G6N2-BROADPHASE-REPORT.md
  evidence/g6n2/

Reference G6M, G6N and G6N.1 distributions are separate and were not
overwritten.
