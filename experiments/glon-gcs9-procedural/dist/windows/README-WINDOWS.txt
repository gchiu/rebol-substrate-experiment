GCS-9 Phase B Windows demonstration
==================================

Run:
  run-gcs9.bat

This starts the 10x10 world: 100 rooms and 180 open portals, seed 42.

Controls:
  W/A/S/D       move
  mouse         look
  ESC           exit

Other commands:
  glon-gcs9.exe --grid 1 1 42
  glon-gcs9.exe --grid 2 5 42
  glon-gcs9.exe --grid 10 10 42
  glon-gcs9.exe --grid-bench 10 10 42 600 0
  glon-gcs9.exe --grid-bench 10 10 42 600 1
  glon-gcs9.exe --grid-test

The host has no grid construction algorithm. It starts the Glon command
`world/build-grid`, copies the generic descriptor into dynamically allocated
host arrays, then renders/navigates the rooms. Phase B uses open portals only;
doors, switches and lights are not dynamically scaled.

No physical Windows playtest is claimed by this packaged build.
