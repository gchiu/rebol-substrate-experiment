GCS-11 Phase B corrected spacecraft and object demonstration
==================================================

Run:
  run-gcs11.bat

Starts the seven-room spaceship section from
glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon with the
GCS-11 spacecraft surface library and Glon-placed objects. The bridge has a
procedural console on the left and an imported CC0 Kenney console on the right
for visual comparison.

Controls:
  W/A/S/D       move
  mouse         look
  ESC           exit

Other commands:
  glon-gcs11.exe --arch glon-root\experiments\glon-gcs11-materials\specs\spaceship-alt.glon
  glon-gcs11.exe --arch-test glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon
  glon-gcs11.exe --object-test glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon
  glon-gcs11.exe --render-diagnostic glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon diag
  glon-gcs11.exe --model-bench 60
  glon-gcs11.exe --arch-bench glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon 600 0
  glon-gcs11.exe --grid 10 10 42
  glon-gcs11.exe --grid-bench 10 10 42 600 0

Set GCS11_OBJECTS=0 to render the approved Phase A surface baseline without
objects. Phase C room recipes are not implemented. No physical Windows
playtest of Phase B is claimed.
