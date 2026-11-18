# Independent catalogue authoring brief

You are an independent spacecraft material author. Use only the approved GCS-7
material catalogue and the scene grammar below. Do not read or modify native C,
C++, OpenKTG, adapter, Glon or engine files. Do not invent operators.

## Task

Create a new 9 m × 7 m × 3.8 m spacecraft service bay with one door, one switch,
one light and a bed/panel. Select 4–5 approved material identifiers and assign
them to wall/floor/ceiling/door/panel/bed. Keep total graph count at or below 8:
each material normally contributes one display graph and its auxiliary normal
graph. Prefer normal maps where they add mechanical relief. Use repeat values
inside the material metadata range.

## Scene grammar (legacy single room)

```text
scene <name>
room width=<m> depth=<m> height=<m>
spawn x=<local> y=1.7 z=<local> yaw=0
component door 0 host=door.0 init=0
place door 0 x=<local> y=0 z=<-depth/2> rotation=0 width=2.5
component switch 0 host=switch.0 init=0
place switch 0 x=<local> y=1.2 z=<-depth/2+0.15> rotation=0 width=0.4
component light 0 host=light.0 init=0
place light 0 x=0 y=<height-0.4> z=0 rotation=0 width=2.2
link switch 0 light 0
<graph blocks copied verbatim from the selected recipe.gcs>
material 0 type=openktg graph=<graph> [normal=<graph>-normal] repeat=<value>
...
surface wall material=<id>
...
```

The recipe files are `materials/<id>/recipe.gcs`. Copy the `openktg`,
`oktg_node` and `oktg_output` lines from each selected recipe into the new scene;
do not change the graph blocks. Select a subset if the eight-graph budget
requires it.

## Catalogue

See `materials/catalogue.json`. It contains descriptions, intended surfaces,
source/translation notes, repeat ranges, expected hashes, previews and
limitations. Choose visually appropriate materials, not the highest node count.

## Deliverable

Write `scenes/ai-session.gcs` and `evidence/ai-session-selection.json` containing
the selected identifiers, repeat values, assignment and a short rationale.
Record any difficulty in `evidence/ai-session-notes.md`. Do not modify the
catalogue, recipes, engine or tests.
