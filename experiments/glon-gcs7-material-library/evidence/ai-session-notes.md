# AI session notes — GCS-7 service bay

## Selection

Five approved identifiers were used: `bulkhead-recessed`, `floor-industrial`,
`door-armoured`, `paint-worn` and `vent-grille`. The scene declares exactly
eight graphs: three display graphs with their auxiliary normal graphs plus the
`paint-worn` and `vent-grille` display graphs.

Graph blocks were copied verbatim from each `recipe.gcs`; only the scene
header, placement lines, material indices and surface lines were authored.

## Difficulties

- **Eight-graph budget.** Five distinct materials with full normal support
  would need nine or ten graphs. Normal relief was kept for the three
  large architectural surfaces (wall, floor, door). The auxiliary
  `paint-worn-normal` and `vent-grille-normal` graphs were omitted; both
  display recipes already terminate in a `bump` node driven by a `normals`
  node, so their colour output still carries surface relief. This is a
  documented budget compromise, not a judgement that the auxiliary normals
  are redundant.
- **No bed/bunk material.** The catalogue has no bedding or soft-goods entry.
  `paint-worn` was reused as a second material entry (`material 5`) at
  `repeat=1.8` so the bed reads as a separate, finer painted-metal surface
  without spending another graph. Repeat entries referencing an existing
  graph are permitted by the grammar and were already used in
  `scenes/ai-authored.gcs`.
- **Repeat choice.** Values are the catalogue defaults for wall, floor, door,
  panel and ceiling. The bed repeat (1.8) is a deliberate reduction inside the
  0.5–8.0 range so the paint abrasion is less visually dominant at close
  range.
- **Tileability.** All selected materials are `edge-close`, not confirmed
  seamless; seam inspection in-engine remains outstanding. `bulkhead-recessed`
  has the smallest edge difference (0.12), while `door-armoured` is also very
  close (0.12/0.06).
- **Translation limitations.** Each material is an approximate Material Maker
  translation; the catalogue limitations still apply and were not treated as
  approval for engine changes. No operators were invented and no recipe graph
  parameters were edited.

## Not modified

No catalogue, recipe, provenance, engine, test or other scene file was changed.
