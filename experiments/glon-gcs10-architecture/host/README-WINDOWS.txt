GCS-10 Phase B architecture demonstration
=========================================

Run:
  run-gcs10.bat

Starts the seven-room spaceship section from
glon-root\experiments\glon-gcs10-architecture\specs\spaceship.glon.

Controls:
  W/A/S/D       move
  mouse         look
  ESC           exit

Other commands:
  glon-gcs10.exe --arch glon-root\experiments\glon-gcs10-architecture\specs\spaceship-alt.glon
  glon-gcs10.exe --arch-test glon-root\experiments\glon-gcs10-architecture\specs\spaceship.glon
  glon-gcs10.exe --arch-bench glon-root\experiments\glon-gcs10-architecture\specs\spaceship.glon 600 0
  glon-gcs10.exe --grid 10 10 42
  glon-gcs10.exe --grid-bench 10 10 42 600 0

Change room dimensions, positions, connections, spawn, palette or component
placements in the .glon spec; no C rebuild is needed. The host consumes the
same generic descriptor as the grid recipe. Phase B uses open portals; no
dynamic component scaling is implemented. No physical Windows playtest is
claimed.
