# Pixel surfaces: the contract

A View node of type custom can own one **pixel surface**: a grid of colours
that Glon fills in bulk and the host draws. This document is the contract
between the two. It was written before the code; "Changes since" at the end
lists what the implementation made us correct.

The host stores and draws pixels. It does not know what they show, computes
nothing from them, and offers no operation on them (no filters, no lines, no
thresholds). All of that is Glon's.

Nothing in S1, the runtime, the evaluator or the collector changes. The
surface uses the path every View command already takes: Glon publishes a batch
with `widget/flush`, and the host reads it by reference after the run.

## 1. The words

`view/glon/view_surface.glon`, loaded with the desktop libraries, defines
three ordinary Glon functions. It has no masm and takes no code cells.

| Word | Effect |
|---|---|
| `view/surface id w h` | gives node `id` a surface of `w` by `h` pixels, all transparent, in place of any it had; `0 0` takes it away |
| `view/pixels id x y w h format cells offset step stride palette` | copies a block of pixels into the surface |
| `view/draw-surface id x y w h` | adds the surface to the node's drawing, scaled into that rectangle |

`view/draw-surface` is one more drawing command beside `view/draw-rect` and
`view/draw-text`. They are drawn in the order given, so a rectangle can lie
under or over a surface, and `view/draw-clear` removes them all. It removes the
drawing command, not the surface. The command refers to the node's surface at
the time of drawing: new pixels show without a new `view/draw-surface`.

## 2. On the wire

`view surface ID W H` and `view draw-surface ID X Y W H` are command lines like
the others.

Pixels do not travel as text. The batch published in `v/out` is a list of
chunks; until now each chunk was a string of command lines. A chunk may now
also be a **block of 12 values**, one transfer:

    [ 1 id x y w h format cells offset step stride palette ]

The first value is the kind of block; 1 is the only one defined. `cells` and
`palette` are strings and everything else is an integer. Chunks take effect in
order, so a transfer sees the commands written before it, and none after.

## 3. Where a pixel comes from

`cells` is an ordinary Glon string: an array of cells, which need not be bytes.
The pixel at column `i`, row `j` of the block (from 0) is the cell

    offset + j * stride + i * step        (0 is the string's first cell)

and lands at `(x + i, y + j)` of the surface. So a part of a larger matrix, one
channel of an interleaved picture, every second row, a mirrored picture or a
transposed one can be sent without rearranging it. `step` and `stride` may be
negative or 0.

## 4. Formats

| `format` | A cell is | Allowed |
|---|---|---|
| 1, colour | `alpha * 2^24 + red * 2^16 + green * 2^8 + blue`, alpha not multiplied in | 0 to 4294967295 |
| 2, grey | a grey level, opaque | 0 to 255 |
| 3, indexed | a place in `palette`, from 0 | 0 to the palette's length - 1 |

`palette` is a string of 1 to 65,536 colours (cells of format 1); for formats 1 and 2 it
must be the empty string. It is used for this transfer only and is not kept:
the surface holds colours.

Formats are numbers, not byte layouts, so a program is the same on machines of
either byte order. How the host stores a surface is its own business.
(Format 1 needs cells of more than 32 bits, as every desktop profile has.)

A transfer replaces what was in the surface, alpha included. Blending happens
only when the surface is drawn over what is below it.

## 5. Drawing

The whole surface is scaled into the rectangle of `view/draw-surface`. Each
screen pixel takes the colour of the nearest surface pixel; nothing is
smoothed. A scale of a whole number therefore shows every pixel as an exact
square. (Pictures shown by `view/image` are still smoothed, as before.) Clips,
the window's scale and moving nodes work as for any drawing. With no surface,
or a rectangle without area, the command draws nothing.

## 6. Who owns what

- **Glon owns `cells` and `palette`.** The host reads them during the take that
  follows the run, copies what it needs, and keeps no reference. It never
  writes to Glon's memory.
- **The batch keeps them alive.** The block is reachable from `v/out` until
  the take, so the collector cannot free them before they are read.
- **They are read after the run, not when `view/pixels` is called.** Glon's
  strings do not change, but a masm routine can write into one. A program that
  does so between `view/pixels` and the end of the event sends the later values.
- **The View node owns the surface**, in the host's memory, outside the Glon
  heap. The collector neither sees nor scans it. 4 bytes a pixel.

## 7. Limits

| | Limit |
|---|---|
| side of a surface | 8,192 pixels |
| one surface | 16,777,216 pixels (64 MB) |
| all surfaces of a view | 33,554,432 pixels (128 MB) |
| pixels transferred in one batch | 33,554,432 |
| palette | 65,536 colours |
| chunks in a batch, strings and transfers together | 1,024, as before |

## 8. Checks

Before it writes anything, the host checks:

1. **the block's shape**: 12 values of the types above, kind 1. A block of any
   other shape is a broken batch. The host does what it does for every broken
   batch: it reports `rejected batch-ref structure` and stops with an error,
   and none of the batch takes effect;
2. **the target**: `id` is a custom node with a surface; `w` and `h` are at
   least 1; the block lies wholly inside the surface;
3. **the source**: the smallest and the largest cell number of section 3 both
   lie inside `cells`. The numbers are bounded first, so the sum cannot
   overflow;
4. **every value**: each cell, and each palette entry, is in its format's range.

A transfer that fails 2, 3 or 4 is **refused whole**: the surface keeps every
pixel it had. A surface that is too large, or that memory cannot be found for,
is refused too, and the node keeps the one it had. The rest of the batch goes
on. A refusal writes a line to standard error, and the application hears the
event `view-surface` with `ID|reason`: one event a batch, for the first refusal
in it. Reasons: `no-surface`, `bad-size`, `outside-surface`, `outside-cells`,
`bad-format`, `bad-value`, `too-large`, `no-memory`.

## 9. Lifetime

| What happens | The surface |
|---|---|
| `view/surface id w h` | the old one is freed, the new one is transparent |
| `view/surface id 0 0` | freed |
| the node, or one above it, is destroyed | freed |
| the node is hidden, moved, or given a new parent | kept |
| `view/draw-clear` | kept, not drawn |
| the view is closed | freed |

The host rebuilds the window's display list after every batch and before it
draws, so no frame refers to a freed surface.

## 10. Compatibility

- Every existing command, word, event and answer is unchanged, and so is what
  existing drawing looks like. A batch without transfers is read exactly as
  before.
- `view capabilities` answers as before. A program that must also run on an
  older host can test whether the word `view/surface` is defined: the library
  comes with the host.
- An older host given a transfer rejects the batch; it cannot misread it.
- In C, `gv_node` and `gv_view` get their new fields last, and
  `GV_DRAW_IMAGE` a new `format`, 2 (as format 1, nearest pixel). A backend
  that does not know format 2 has to be taught it; both backends here are.

## 11. Left out

Reading pixels back; formats of packed bytes; smoothing; scrolling or copying
within a surface; more than one surface a node (use nodes on top of each
other); sharing a surface between nodes; surfaces in Intent's own vocabulary (a
`box` gives an application the node).

## Changes since

The contract was committed before the code. Since then only one sentence was
corrected: section 4 said that a palette belongs to format 1; it is format 3's,
and its entries are colours of format 1.

`view/tests/test_surface.c` checks sections 1 to 9 (`make -C view
test-surface`, also under AddressSanitizer).
