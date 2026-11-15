# G6I.0 — actual RAM and asset compression audit (G6h.2)

Worktree: `/mnt/d/repos/glon-worktrees/glon-avp-g6h2-audit`
Audit base: G6h.2 `4b942b3`, packaged exe SHA-256
`6b5e78232139aea6fd10a937595e4617fcd623126729f344b40281a395b8f1c1`
Audit date: 2026-11-16. **Measurement only; no G6i title implementation or asset
changes were made.** G6h.2 remains unaccepted.

## 1. Verified VM cell size and memory map

`cell` is `intptr_t`; this is a 64-bit Windows build, so **one cell = 8 bytes**.
`MEM_CELLS=65536`, therefore VM address-space capacity is **524,288 bytes**.
The machine is one contiguous C object, `cell M[MEM_CELLS]` in `s1.c`; there is
no per-region native allocation. Windows maps it as zero-initialized process
image/BSS pages. Resident pages are not separately isolatable without touching
the mapping, so they are included in the native process numbers below.

| VM region (cells) | Bytes | Meaning |
|---|---:|---|
| `0..255` | 2,048 | registers / scratch / host variables |
| `256..24,575` | 194,560 | emitted code + GC/backend state region (reserved) |
| `24,576..32,767` | 65,536 | GC state / D1 / gaps; stacks tops at DS 16,384 and RS 24,576 |
| `32,768..39,999` | 57,856 | managed heap reserved; **high 34,080 frontier = 1,312 cells used = 10,496 B observed** |
| `40,000..64,999` | 200,000 | loader arena reserved; **18,498 cells used = 147,984 B; 6,502 free = 52,016 B** |
| `65,000..65,047` | 384 | M1 task table |
| remaining tail | ~3,904 | wrappers/alignment/free |

- The loader arena includes the **global context**: capacity 512 bindings,
  allocated as `3 + 2*512 + 512 = 1,539 cells` = **12,312 B**. At 274 bindings
  the active data is 548 cells plus context/hash overhead; it is inside loader
  occupancy, not additional.
- The G6h loader expansion `[54,800,65,000)` **overlaps the unused M1 task
  arena**; AVP uses no M1 tasks in this build. The task table is above 65,000.
- Managed heap high-water is an observed frontier, not a reservation and not a
  peak over the entire process lifetime if the runtime later rewinds it.
- Do **not** sum VM capacity, loader occupancy, and managed-heap high: code,
  stacks, loader and heap are disjoint cells within the same 524,288-byte `M`;
  native process RSS/commit adds non-Glon mappings and GPU/audio/OS overhead.

## 2. Actual Windows process RAM

Packaged G6h.2 executable, native Windows, AMD Radeon driver, 960/640-class GL
window; sampled through Windows Process V2 / Get-Process and GPU performance
counters. The packaged exe is 7,005,184 bytes on disk; disk size is not RAM.

| Sample | Working set | Private working set | Private committed | Virtual bytes | GPU process total |
|---|---:|---:|---:|---:|---:|
| 0.2 s, still initializing | 10,973,184 | 0 | 2,912,256 | 4,528,234,496 | 52,355,072 |
| 0.5 s, first playable/all four active | 171,696,128 | 133,910,528 | 151,474,176 | 5,033,676,800 | 72,425,472 |
| 1.0 s, active | 174,792,704 | 133,922,816 | 151,814,144 | 5,054,648,320 | 73,474,048 |
| 2–4 s, steady active | 174,788,608 | 133,910,528 | 152,883,200 | 5,071,425,536 | 73,474,048 |

Observed packaged peaks: **working set 175,849,472 B (167.7 MiB)**, **virtual
bytes 5,088,202,752 B**, private committed ~**152.9 MB**. Private working set
was 133.9 MB in these samples. The process virtual address space is dominated by
DLLs, GPU driver/shared mappings and reserved image space; it is **not resident
RAM**.

Instrumented audit checkpoints (separate `doom-audit.exe`, same game logic,
game visible, objects mode enabled; in-process `GetProcessMemoryInfo`):

| State | Working set | Private committed | Peak working |
|---|---:|---:|---:|
| 00 process start | 6,844,416 | 2,334,720 | 6,844,416 |
| 01 after init/audio/load | 98,865,152 | 114,397,184 | 100,454,400 |
| 02 first playable | 157,335,552 | 154,669,056 | 160,296,960 |
| 03 all four active | 158,519,296 | 154,669,056 | 160,296,960 |
| 04 combat/animation | 160,825,344 | 154,669,056 | 160,825,344 |
| 05 all scuttlers dead | 157,368,320 | 148,975,616 | 161,820,672 |
| 06 repeated restarts | 159,166,464 | 150,003,712 | 161,820,672 |
| 07 peak checkpoint | 159,232,000 | 150,089,728 | 161,820,672 |

The packaged executable's steady working set is ~175 MB; the instrumented
audit is lower (~158–161 MB) on the same machine. The difference is attributed
to instrumentation/window/scene path and is recorded as a measurement
uncertainty, not silently reconciled. Packaged peak is used for the summary.

Thread stacks/native heap: main PE stack reserve is **16 MiB**, initial commit
**4 KiB** (`SizeOfStackReserve/Commit`); SDL audio thread stack and a
per-allocation native heap breakdown are **N/A** (not separately measurable with
the available tooling).

## 3. GPU texture inventory and memory

All uploads are uncompressed `GL_RGBA8`; `gl_upload` uses no mipmaps. Counts and
calculated bytes are from the actual upload table:

| Resource | Count / dimensions | Calculated bytes |
|---|---:|---:|
| Panel/service/floor/ceiling | 5 × 64×64 | 81,920 |
| G5x2 blast-door leaves | 2 × 840×1470 | 9,878,400 |
| Objects | 4 × 64×96 | 98,304 |
| Adult directional frames | 7 (137×192…213×253) | 1,114,704 |
| Orientation test | 1 × 128×192 | 98,304 |
| Corridor art | 3 × 512×512 | 3,145,728 |
| Weapon | 768×406 | 1,247,232 |
| Scuttlers | 49 × 64×32 | 401,408 |
| G5Z HUD atlas | 512×256 | 524,288 |
| **Calculated texture storage** | | **15,821,731 B (15.09 MiB)** |

Observed Windows GPU process counters at steady state: **Total committed
73,474,048 B**, dedicated **12,943,360 B**, shared **60,530,688 B**; peak about
**73.5 MB**. These are driver process memory counters, not a direct VRAM
reading; shared driver/backbuffer allocations dominate and raw texture bytes are
not additive to them.

CPU-side texture arrays remain in the executable `.rdata`; upload staging RGBA
buffers are freed per upload; GPU-resident copies are separate. The orientation
texture is uploaded in every GL run although only used by `--gl-orient`; it is a
candidate unused asset.

## 4. Asset compression inventory

| Asset group | Source / storage | On-disk / source | Decoded/runtime | Embedded? | Retained? |
|---|---|---:|---:|---|---|
| Scuttler PNG frames | 65 PNG files | 200,669 B | 49 runtime RGBA64×32 | No (repo) | Source only |
| Scuttler C header | `scuttler_sprites_g6h.h` | 1,213,107 B source | **401,408 B `.rdata`** | Yes | Yes |
| Scuttler source sheet | PNG | 1,756,853 B | not runtime | No | Repo only |
| Adult G5s header | `alien_sprites_g5s.h` | 3,631,370 B source | 1,114,704 B raw | Yes | Yes |
| Weapon header | `weapon_sprites.h` | 3,743,377 B source | 1,247,232 B raw | Yes | Yes |
| Corridor art header | `corridor_textures.h` | 10,486,126 B source | 3,145,728 B raw | Yes | Yes |
| Orientation header | `orientation_test.h` | 327,867 B source | 98,304 B raw | Yes | Only tests |
| G5x2 doors | external RGB | 7,408,800 B | 9,878,400 B GPU | No | Yes |
| Blast doors | external RGB | 2,025,300 B | not loaded by runtime | No | **Not used** |
| Ambient audio | WAV | 2,998,920 B | 2,998,806 B mono int16 | No | Yes |
| SFX | 6 WAVs | 724,378 B | 723,832 B mono int16 | No | Yes |

The generated scuttler header is **uncompressed C integer literals**, not PNG.
Its compiled payload is 401,408 B of RAM/rodata regardless of the source PNG
compression. Audio WAVs are decoded to mono int16 PCM in RAM; their source bytes
remain on disk only. Source sheets/reference art (56 MB in `assets`) are not in
the Windows distribution and are not runtime RAM.

## 5. Executable and distribution size breakdown

G6h.2 `doom.exe` sections:

- `.text`: 634,454 B code
- `.rdata`: 6,361,172 B embedded assets/constants
- `.data`: 512 B
- `.pdata`: 5,148 B; `.tls` 16 B; `.reloc` 476 B; headers/padding; image size **7,602,176 B**
- PE reports 0 initialized BSS; the 524,288-byte `M` is one static zero-initialized
  object in the process image/BSS mapping, not a separate native allocation.

Distribution payload (`du -sb` = 22,548,125 B; file bytes 22,515,357 B):

| Item | Bytes |
|---|---:|
| `doom.exe` | 7,005,184 |
| SDL2.dll | 2,284,544 |
| G5x2 doors (raw RGB) | 7,408,800 |
| Blast doors (unused raw RGB) | 2,025,300 |
| Audio (WAV) | 3,723,298 |
| `.glon` files | 55,970 |
| attribution/readme/licenses | 8,689 |
| other payload/padding | remainder |

## 6. Duplicate or unnecessarily retained assets

- `blast-door-left/right.rgb` are **2,025,300 B** in the distribution and are
  not loaded by `gl_blast_door` (which uses corridor art and geometry).
- `orientation_test.h`/`GT_ORIENT` is uploaded in all GL runs (98,304 B GPU +
  98,304 B embedded) but is only used by the orientation diagnostic shot.
- Scuttler data is duplicated across source PNG/sheet (repo), generated raw C
  header (embedded), and GPU RGBA; the shipped runtime retains header + GPU.
- Adult source reference packs and old `alien_sprites[_g5m/_g5q].h` are in the
  repo but not compiled into the distribution.
- Doors are external raw RGB, decoded to temporary RGBA and uploaded; the
  external raw RGB remains on disk (not RAM).
- Audio WAVs remain on disk and decoded PCM remains in CPU RAM.
- No identical scuttler PNG frames were found (65 files, 65 unique hashes);
  frame deduplication has no measured benefit for those files.

## 7. Compression opportunities, ranked

| Rank | Option | Distribution saving | CPU RAM saving | GPU saving | Decode/risk |
|---:|---|---:|---:|---:|---|
| 1 | Remove unused blast-door RGB and orientation upload | **~2.03 MB** + 98 KB | 98 KB rodata | 98 KB | Low; verify no test/asset expectation |
| 2 | Losslessly compress scuttler header (gzip/zlib of raw 401,408 B) | **264,608 B** vs raw | 264,608 B rodata | 0 (still RGBA GPU) | Low/medium; deterministic zlib decode, add buffer |
| 3 | Convert external G5x2 door RGB to PNG/lossless | **~1.29 MB** vs raw | staging only; no persistent saving | 0 | Medium; image decoder, startup cost |
| 4 | Palette/RLE sprite headers (scuttler/adult) | up to ~0.25 MB scuttler + adult estimate | similar rodata | 0 unless expanded | Medium; conversion + decode |
| 5 | Embed compressed corridor/weapon/adult blobs | not measured; potentially ~1–2 MB | rodata reduction | 0 | Medium; lossless codec and startup |
| 6 | RGBA4/RGBA4444 or GPU-compressed textures | 0 | 0 | **~7.9 MB at 50%** for 15.82 MB raw estimate | High visual/regression risk |
| 7 | OGG/Opus audio/streaming | up to ~3 MB disk | up to ~3.7 MB decode RAM if streamed | 0 | High complexity; decoder/stream integration |
| 8 | Atlas / frame dedupe | 0 measured (no duplicate frames) | 0 | 0 | No measured benefit |

The only measured, low-risk wins are unused assets and lossless compressed
headers. GPU savings are not demonstrated by raw texture bytes alone because
driver/shared GPU process memory dominates the observed counters.

## 8. Startup RAM figures safe to display in G6i

Safe static/derived figures:

- VM address-space capacity: **65,536 cells / 524,288 B**, explicitly labelled
  address-space capacity, not physical allocation.
- Loader reserved **25,000 cells / 200,000 B**; current occupied **18,498 cells /
  147,984 B**; free **6,502 cells / 52,016 B**.
- Global bindings **274 / 512**; context capacity **1,539 cells / 12,312 B**
  inside the loader.
- Managed heap reserved **7,232 cells / 57,856 B**; observed high **34,080**
  frontier = **1,312 cells / 10,496 B**.
- Observed Windows process (environment-specific, label as observed): active
  working set **~172–175 MB**, private committed **~152.9 MB**, peak working set
  **175,849,472 B**, GPU process total **73,474,048 B**, dedicated GPU
  **12,943,360 B**.

Do not display “65,536 cells of RAM” or add VM/loader/heap/GPU/native figures as
if disjoint.

## 9. Measurement commands and reproducibility

```sh
cd /mnt/d/repos/glon-worktrees/glon-avp-g6h2-audit/experiments/glon-doom
make -B audit-windows
# diagnostic audit, markers and state samples:
powershell.exe -NoProfile -ExecutionPolicy Bypass -File audit_memory.ps1 \
  -Exe 'D:\...\build-win-audit\doom-audit.exe' \
  -Dir 'D:\...\evidence\g6h2-audit\raw' -Width 960 -Height 600
# packaged G6h.2 baseline:
powershell.exe -NoProfile -ExecutionPolicy Bypass -File audit_packaged.ps1 \
  -Exe 'D:\...\dist\windows\doom.exe' -Dir 'D:\...\evidence\g6h2-audit\package'
# loader/globals with objects:
DOOM_ROOT='D:\...\glon-avp-g6h2-audit' \
  build-win-audit\doom-audit.exe --loader-report --objects
```

Instrumented exe is `build-win-audit/doom-audit.exe`; it is not part of the
G6h.2 distribution. Frozen S1 check passed unchanged
(`f90496c26dc45c7a387d8fc8639cd2781507d3d2`).

## 10. Uncertainties and unavailable measurements

- Direct VRAM is unavailable; GPU counters are Windows driver process
  counters (shared/dedicated), not a hardware VRAM allocation report.
- Private working set was sampled externally (133.9 MB) and is not available as
  a stable per-state in-process field.
- Native heap per-allocation, SDL audio thread stack, and BSS page residency are
  **N/A**; the main PE stack is 16 MiB reserve/4 KiB initial commit.
- Instrumented audit working set (~158–161 MB) is lower than packaged exe
  steady state (~175 MB); exact cause not isolated. Packaged peak is reported.
- Cold startup: audit init was ~1.70 s and first-frame code had a diagnostic
  hold; exact cold process-to-frame timestamp is not independently captured.
  Tick-only `--bench 60` remained **9.36 ms/tick** (frame 167.60 ms).
- Compression figures are estimates except where a measured byte count is
  shown; no asset optimization was applied.

## Summary table

| Category | Reserved | Committed | Resident | Peak |
|---|---:|---:|---:|---:|
| Glon VM | 524,288 B | N/A | N/A | N/A |
| Native process | 5,088,202,752 B VAS | 152,883,200 B | 174,788,608 B | 175,849,472 B |
| Graphics textures | 15,821,731 B estimate | 73,474,048 B GPU process | N/A | ~73,474,048 B |
| Audio buffers | 3,722,638 B | 3,722,638 B | N/A | 3,722,638 B |

All figures are observations from the documented environment; no figure above
is a claim of physical VRAM or of the machine physically allocating 65,536
logical cells.
