GCS-11 industrial cargo bay demonstration
=========================================

Run:
  run-gcs11.bat

Starts the seven-room spaceship section from
glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon.

The bridge, medical bay, laboratory and crew quarters retain the approved clean
GCS-11 appearance. The cargo bay is the industrial compartment: palette 3
remaps the same eight OpenKTG graphs to metallic walls/ceiling, and Glon places
structural ribs, overhead beams, pipe and duct runs, industrial lights, cargo
racks, containers, hazard floor markings, floor grates, machinery and a control
console. The bridge still has a procedural console on the left and the imported
CC0 Kenney console on the right for comparison.

Walk from the bridge through the laboratory corridor into the cargo bay; the
portals are open.

Controls:
  W/A/S/D       move
  mouse         look
  ESC           exit

Other commands:
  glon-gcs11.exe --arch glon-root\experiments\glon-gcs11-materials\specs\spaceship-alt.glon
  glon-gcs11.exe --arch-test glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon
  glon-gcs11.exe --object-test glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon
  glon-gcs11.exe --render-diagnostic glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon diag
  glon-gcs11.exe --arch-shot glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon shots
  glon-gcs11.exe --model-bench 60
  glon-gcs11.exe --arch-bench glon-root\experiments\glon-gcs11-materials\specs\spaceship.glon 600 0
  glon-gcs11.exe --grid-test 10 10 42
  glon-gcs11.exe --grid-bench 10 10 42 600 0

Set GCS11_OBJECTS=0 to render the surface baseline without objects. The
industrial palette adds no new OpenKTG texture graphs and does not raise the
2,097,152-byte retained texture budget. Yellow/black hazard markings are flat
geometry, not a texture. Phase C room recipes are not implemented. No physical
Windows playtest of this industrial milestone is claimed.
