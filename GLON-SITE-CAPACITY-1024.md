# Static site capacity 640 → 1,024 (server-https profile)

Date: 2026-11-29
Branch: `ci/glon-site-cap` (from `99e7aefc`), experiment only
Status: implemented and verified on the branch; **not merged, not deployed**

## Goal

Give the server-HTTPS profile enough static function-site capacity for Glon
Worlds W5.7 (groups) and W5.8 (invitations) without changing frozen S1
semantics, the 64K low map, GC, task scheduling or any database/API.

## Design

The site-parent table was a fixed 640-cell region in the low gap
(`SITE_PARENT_BASE 32024`, ends 32663) between the G1 visual buffer and the
managed heap at 32768, with `RV_ESC_*` scratch at 32664–32671. The gap is ~750
cells, so 1024 cannot fit there without moving the frozen heap base.

Instead, a profile with `SITE_CAP > 640` places the table in a **new tail
region after the M1 task table**:

```
loader heap    [1121344, 1621344)
M1 arena       [1621344, 1631544)
task table     [1631544, 1632080)
site parents   [1632080, 1633104)   <- 1024 cells
tail           [1633104, 1634128)
```

The frozen low map is untouched: `GC_HEAP_BASE` stays 32768, `RV_ESC_*` stay at
32664–32671, and the G1 buffer is unchanged. The constrained profile keeps the
legacy 640-cell low layout exactly.

Implementation:

- `profiles/*.profile`: new `SITE_CAP` key (640 everywhere; 1024 for
  `server-https`).
- `scripts/glon-profile.sh`: reads `SITE_CAP`; emits
  `R0S1_SITE_PARENT_BASE/CAP`; for >640 it allocates the tail region and grows
  `MEM_CELLS` by the table size; `layout.txt` reports the region.
- `r0_s1.h`: `SITE_PARENT_BASE/CAP` are overridable from the profile; the
  low-gap static asserts apply only when the base is 32024.
- `r0_s1_layout.h`: tail-placement asserts (`>= task table end`,
  `+ CAP <= MEM_CELLS`) and map comment.

## Measurements

**Actual site usage** (instrumented temporarily, not committed):

- W5.6 application + all loaded vocabularies (prelude, strings, http, file,
  file-stream, sqlite, sec, task, web, json): **537 sites**.
- At the old cap 640: **103 free**.
- At the new cap 1024: **487 free**.

> This corrects the earlier estimate of ~582 used / ~58 free, which over-counted
> the vocabularies. The compact W5.7 spike (434 app sites) therefore did **not**
> exhaust the 640 table (434 + 145 vocabulary sites ≈ 579); its startup failure
> was a context/structure problem, not `site_table_full`. The capacity increase
> is still needed for the full W5.7/W5.8 designs and gives ample margin.

**Memory** (server-https, generated layout):

| Metric | Before | After | Delta |
|---|---|---|---|
| MEM_CELLS | 1,633,104 | 1,634,128 | +1,024 cells (8,192 B) |
| Managed heap | 1,048,576 | 1,048,576 | 0 |
| Loader | 500,000 | 500,000 | 0 |
| Task arena/table | 10,200 / 536 | 10,200 / 536 | 0 |

Constrained profile: byte-identical layout (no tail table).

**Startup / RSS** (W5.6 app, fresh temp io-root, 3 runs each):

| Build | Listen | Startup (ms) | RSS (KB) |
|---|---|---|---|
| 640 | yes | 210 / 248 / 268 | 13,656 / 17,756 / 13,664 |
| 1024 | yes | 254 / 259 / 281 | 17,684 / 13,656 / 15,692 |

No measurable regression; RSS variance is page-cache/GC noise. Structural
memory increase is the 8 KB table.

## Verification

- `make profile-check`: PASS (8 profiles); server-https layout prints the site
  region; constrained unchanged.
- `./check-frozen-s1.sh`: OK (`f90496c…`), frozen files untouched.
- `make w5.6-test` on this branch (server-https 1024): W5.6_REPLIES and
  W5.6.1_EXCERPT PASS.
- `make test`: see the run log; core suite on the default 640 build.
- W5.6 application starts and serves on both builds.

## Headroom for W5.7 / W5.8

Measured 537 used; W5.7 compact estimate ~40–50 additional sites, W5.8 ~30–40
→ ~620 total, leaving ~400 sites free. The capacity is no longer the blocker;
the remaining work is the application implementation (groups, invitations) and
the async/context structure (see the callback finding).

## Compatibility

- Parse-time table only: no data, schema, API or storage change.
- `SITE_CAP` defaults to 640; profiles that do not raise it keep their exact
  layout. Binaries must be rebuilt; no runtime format change.
- Frozen S1 files are not edited; the generated S1 copy still uses heap base
  32768. Site ids are not persisted.

## Boundary

Experiment branch only. No merge, no deployment, no production change.
