# GCS-2 scene description format

## Coordinate system and units

- Units are metres.
- Room is centred at the world origin: `x` right, `z` toward the spawn/front,
  `y` up.
- Room bounds are `x=-width/2..width/2`, `z=-depth/2..depth/2`,
  `y=0..height`.
- The door portal is on the back wall at `z=-depth/2`; door 0 is the only
  rendered/collidable door. Logical doors 1..6 may have placements for
  activation tests but `host=none` and are not rendered.
- A corridor, if present, is directly behind the door, centred on door 0.
- Switch/light rotations are 0/90/180/270; bed rotations are 0/180.

## Records

```text
scene <id>
room width=<m> depth=<m> height=<m>
spawn x=<m> y=<m> z=<m> yaw=<degrees>
corridor width=<m> depth=<m>       # optional
component <door|switch|light> <id> host=<object|none> init=<0|1>
place <door|switch|light> <id> x=<m> y=<m> z=<m> rotation=<deg> width=<m>
prop bed <id> x=<m> y=<m> z=<m> rotation=<deg>
link switch <switch-id> light <light-id>
```

## Validation

The loader rejects:

- missing/invalid scene or room;
- malformed records, duplicate components/placements/links;
- unsupported primitive names;
- out-of-range component IDs, positions or initial states;
- door 0 not on the back wall, unsupported door rotation, too-wide door;
- visible switch/light without a placement, or non-visible with a placement;
- corridor wider than the door;
- link IDs outside the active component counts;
- duplicate links to one light;
- missing contiguous active IDs;
- malformed bed rotation/count.

No expressions, conditionals, includes or script evaluation are accepted.
Capacity is fixed: 7 doors, 2 switches, 2 lights, 6 beds.

## Save/reload

The host writes the same format with `scene_save` and reloads it into a fresh
`r0_s1_init` session. IDs, host associations, initial state and links must
survive. The saved file is `evidence/<scene>/scene-saved.gcs` for screenshots
and `/tmp/gcs2-<scene>-saved.gcs` for tests.
