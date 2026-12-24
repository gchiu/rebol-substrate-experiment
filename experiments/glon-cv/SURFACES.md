# Pixel surfaces against the optimized checkpoint

What the generic pixel surface of the View host (`view/PIXEL-SURFACE.md`) does
for both applications, compared with the version before it, commit `c3868d6`.
24 December 2026.

S1 and the runtime are unchanged. All image processing is still in Glon. The
host gained one thing: it copies cells of a Glon string into a grid of colours
and draws the grid. It knows nothing of images, edges or lines.

## Linux

x86-64, one machine, one program at a time, 256 x 256 images (`square`, `leaf`).

What a user waits for, by the clock, in the program's own loop with its rests
(`tests/turns_test.c`, two runs):

| Seconds | Checkpoint | Surfaces |
|---|---:|---:|
| Line detection, first image done | 4.5 to 4.8 | 0.9 |
| Line detection, Load | 4.5 to 4.6 | 1.1 to 1.2 |
| Get Lines at threshold 32 (499 lines) | 9.0 to 9.1 | 3.8 |
| Get Lines at threshold 60 (18 lines) | 0.7 | 0.09 |
| Another contrast | 2.6 | 0.06 |
| Contour, first image done | 0.67 | 0.5 |
| Contour, Load | 0.9 to 1.0 | 0.5 |
| Freeman Chain Code | 0.4 | 0.16 |

The longest time without a look at the mouse:

| Seconds | Checkpoint | Surfaces |
|---|---:|---:|
| Line detection, loading | 0.75 to 0.86 | 0.5 to 0.85 |
| Get Lines at 32 | 0.9 | 0.67 |
| Another contrast | 0.73 | 0.05 |
| Contour, loading | 0.55 to 0.9 | 0.5 |

Loading a file is what holds the window now: 0.4 to 0.8 s in which Glon reads
the numbers, one or two garbage collections among them.

Drawing alone, milliseconds of work (`tests/profile.c`):

| | Checkpoint | Surfaces |
|---|---:|---:|
| edges, with the threshold | 670 to 990 | 16 |
| Hough space, with the grey picture | 1,950 to 2,260 | 32 |
| 499 lines | about 6,350 | about 700 |
| the host's part of a transfer, 65,536 pixels | | about 0.45 |
| redraw of the window | 19 to 20 | 1.1 to 1.9 |

"499 lines" is what is left of Get Lines after the search for peaks (1.9 s),
which is unchanged, and is now the largest part of it. It includes the time to
show the lines 63 times while they are found.

Peak memory of the test programs, MB:

| | Checkpoint | Surfaces |
|---|---:|---:|
| Line detection, four images | 42 to 71 | 32 |
| Contour, four images | 32 to 33 | 32 to 33 |

A surface of 256 x 256 takes 256 KB in the host. Line detection has four, contour
three. Line detection keeps two more matrices of 67,840 cells in Glon
once lines have been asked for. The thousands of rectangles they replace took more.
The program grew by 4 KB, to 322 KB stripped.

## Windows

AMD Ryzen 5 7535U, Windows 11, visible windows, real mouse clicks. Three runs of
each version in turn; the middle one, seconds. The new program is the project's
Windows port of the host with the same change (`windows/BUILD.md`).

| | Checkpoint | Surfaces |
|---|---:|---:|
| Line detection, window visible | 1.03 | 1.47 (see below) |
| Line detection, first image done | 7.78 | 3.87 |
| Get Lines at threshold 32 | 14.40 | 4.99 |
| - longest time without an answer, start | 1.25 | 1.34 |
| - longest time without an answer, Get Lines | 1.39 | 1.52 |
| - gaps of over 1 s in Get Lines | 5 | 2 |
| - peak memory, MB | 104 | 72 (one run 97) |
| Contour, window visible | 1.09 | 0.99 |
| Contour, first image done | 2.78 | 2.45 |
| Freeman Chain Code | 0.49 | 0.33 |
| - longest time without an answer, start | 0.99 | 0.92 |
| - longest time without an answer, Chain Code | 0.43 | 0.29 |
| - peak memory, MB | 72 | 72 |

- **The longest wait did not get shorter in line detection.** It is a turn of work, planned as
  0.4 s on the Linux machine, and over twice that here, with a collection in
  it. There are fewer of them.
- **The window came 0.4 s later** because a palette of 4,096 colours was made one
  by one at the start. That is corrected since: on Linux the start went from 0.4
  to 0.2 s, which is the checkpoint's. It was not measured again on Windows, and the figures above are from
  before.
- Why one run of three peaked at 97 MB is not known.
- `test_surface`: 148 checks pass. RedCV: 176 contour and 40 line detection
  comparisons on four images, 0 differ. Buttons in the middle of the work: all
  end the same.
- All 12 pairs of windows compared, after the start and after the click, are
  identical. Threshold +8 while lines appeared ended at 40 with RedCV's 381 lines.

## The answers and the pictures

- **RedCV:** 384 comparisons for contour and 90 for line detection, on nine
  images: 0 differ.
- **Pictures:** both windows are pixel for pixel the checkpoint's, on all four
  test images, line detection at thresholds 100 and 32, and at 12 and 5 on
  three of them, two of which are shown enlarged.
- **Buttons pressed in the middle of the work:** the same end as one after the
  other.
- **The compiler and the routines:** 240 random programs and the applications'
  routines, both targets against the notation executed directly: 0 differences. The
  memory contracts hold for every masm routine.

## The host

- `view/tests/test_surface.c`: 148 checks of transfers, formats, bounds,
  refusals, broken batches, lifetime, collections and drawing; all pass, also
  under AddressSanitizer.
- The older View tests: the core, table and Glon tests pass. The GUI
  regression script has the same result, suite for suite, as at the checkpoint:
  11 steps pass and 8 fail in both. The failures are this branch's
  (a missing tag, a demo that does not load, two cases of the backend test), not this change's. Because a
  suite stops at its first failure, 125 cases were also run one by one with
  two memory profiles. All ended as at the checkpoint, except four that
  changed from run to run while both versions ran at once; alone they passed three
  times out of three in both.
- The library has three functions, no masm, and takes no code cells. It uses about 176
  cells of a program's heap.

## How the applications use it

- **Contour** shows its black and white image with one transfer, and the border
  with another on a node over it. The bounds are still four rectangles.
- **Line detection** sends the edges as one block and the Hough space as 256
  rows, each taken from the accumulator row that belongs there.
- **Lines** were 45,736 rectangles. They are now pixels, worked out in Glon.
  There was no room for a line routine: 5 code cells were free. But the
  Hough transform already is one. It adds 1 along a curve for every point, and
  a line is such a curve. So `cv/hough` was given its width and row distance as
  parameters, and draws the lines into a matrix that counts how many
  lines cross each pixel. The palette shows 0 as clear and anything else as green.
  Line detection uses 932 of the 935 cells now.

## What is left

- The search for peaks: 1.9 of the 2.7 s of work in Get Lines at 32. It is ordinary Glon
  because the code space is full.
- Turns of a guessed length: Glon has no clock, and the host runs `next` before
  it looks at the mouse (`PERFORMANCE.md` has proposals). They set the longest
  wait now.
- Reading a file without looking at the mouse. None of these was changed.

## How to repeat it

    ./check.sh
    make -C ../../view test-surface
    build/profile ../.. experiments/glon-cv/hough_app.glon \
        experiments/glon-cv/images/square.pgm "Get Lines" thresh 32
