# GCS-7 scene format used by the material library

GCS-7 does not add scene syntax. It uses the frozen GCS-6 format; the relevant
records are:

```text
scene <name>
room width=<m> depth=<m> height=<m>
spawn x=<local> y=<m> z=<local> yaw=<deg>
component door|switch|light <id> host=<object> init=<0|1>
place door|switch|light <id> x=<local> y=<m> z=<local> rotation=<deg> width=<m>
link switch <id> light <id>

openktg <graph-name> size=256
oktg_node <id> op=<operation> ...
oktg_output node=<id>
material <id> type=openktg graph=<graph-name> [normal=<normal-graph>] repeat=<m>
surface wall|floor|ceiling|door|bed|panel material=<id>
```

The eight approved graph blocks are copied from `materials/<id>/recipe.gcs`.
Each material recipe is also a standalone scene for validation/preview.
`tools/build_scene.py` assembles clean/worn/AI scenes and enforces the eight-graph
limit. `repeat` is metres per texture; collision is unaffected.
