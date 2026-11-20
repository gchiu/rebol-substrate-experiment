GCS-13 cargo bay - startup-generated lighting probes
====================================================

Run: run-gcs13-bay.bat  (no arguments; generated indirect lighting enabled)
Run: run-gcs13-direct.bat  (same scene with generated lighting disabled)

The experiment uses the accepted GCS-12 cargo bay and its QUOD textures
unchanged. A Glon scene directive configures a 16x12x6 probe lattice in the
cargo room; the host ray-traces a small bounded field at startup and reuses it
for every frame. Geometry, collision, object definitions, material recipes and
the 100-room generator are unchanged.

Runtime modes (environment variable GCS13_PROBE_MODE):
  full / 1     direct lighting + generated indirect field (default)
  only / 2     generated probe field only, low ambient fill
  off / direct / 0   accepted GCS-12 direct lighting

The field is indirect only; the combined path replaces part of the flat
industrial ambient rather than adding a second direct-light term. It is static:
moving objects, opening doors, switching lights and destroying equipment do not
update it in this experiment.

QUOD textures remain CC0 1.0. Provenance and licence are included. Voluntary
acknowledgement: textures by Daivuk (David St-Louis), QUOD collection, CC0 1.0.
No endorsement implied.
