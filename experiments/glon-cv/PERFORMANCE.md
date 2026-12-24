# Performance: where the time and the code space went, and what changed

This is the version at commit `c3868d6`, which drew with rectangles. What came
after it, the first limit below removed, is in `SURFACES.md`.

Both applications against the release `glon-cv-experimental-1`, 24 December
2026. S1, the runtime and the host are unchanged, there is no C in either
application, and no new release was made. Linux x86-64, one machine, one
program at a time, unless a section says otherwise.

## Result

| | Release | Now |
|---|---:|---:|
| Line detection, first image done | 16.8 s | 4.5 s |
| - its window opens after | 16.8 s | 0.2 s |
| - longest time without an answer to the mouse | 16.8 s | 0.8 s |
| Get Lines at threshold 32 (499 lines) | 34.4 s | 9.0 s |
| Get Lines at threshold 100 (4 lines) | 1.7 s | under 0.1 s |
| Contour, first image done | 1.1 s | 0.7 s |
| - its window opens after | 1.1 s | 0.2 s |
| Contour, Load | 0.7 s | 0.9 s |
| Contour, Freeman Chain Code | 0.3 s | 0.4 s |

"Now" is time by the clock in the program's own loop, with its rests; the work
itself is less (next table). Contour had little to gain: its loops were compiled
already. Loading there varies between 0.7 and 0.9 s with whether a garbage collection
falls in it (about 0.3 s each).

Every answer is still RedCV's: 384 comparisons for contour and 90 for line
detection, on nine images, with no difference beyond RedCV's own rounding.
The windows are the release's pixel for pixel, for both applications on all four
test images, line detection at thresholds 100 and 32. The compiler was tested
again with 546 random programs, both targets against the notation executed
directly, without a difference, and the memory contracts hold for every masm
routine. Peak memory of the line detection test is 67 to 72 MB; the release's was 64.

## On Windows

The release's own program with the release's and the new application files, in
visible windows with real clicks. AMD Ryzen 5 7535U, Windows 11. Middle of 3
runs, seconds; the release's Get Lines was run once.

| | Release | Now |
|---|---:|---:|
| Line detection, window visible | 48.4 | 1.0 |
| Line detection, first image done | 48.7 | 7.7 |
| Get Lines at threshold 32 | 56.1 | 14.2 |
| Contour, window visible | 2.5 | 0.9 |
| Contour, first image complete | 2.8 | 2.6 |
| Freeman Chain Code | 0.44 | 0.42 |

The longest time without an answer is about 1.2 s at the start of line
detection, 1.4 s in Get Lines (56 s in the release, which Windows called hung)
and 1.0 s at the start of contour. Those are turns: one lasts about 0.4 s on the Linux
machine and over twice that here, because Glon cannot read a clock (below).
Polling every 50 ms showed up to 2.1 s, most likely two turns with an answer
between them that the poll missed; the figures above are from one run that
waited for each answer. The windows are pixel for pixel the release's. Peak
memory is 104 MB for line detection (release 102) and 72 MB for contour (72).

## Where the time goes

Line detection on `square`, 256 x 256, milliseconds, `tests/profile.c`. It times
Glon and the host separately, event by event.

| Stage | Release | Now | What changed |
|---|---:|---:|---|
| read the file, make the matrices | 746 | 481 to 774 | less garbage from making matrices |
| edges (convolution) | 112 | 86 | remainder operator, better loops |
| black and white | 1,767 | 16 | compiled: a 1 x 1 convolution |
| drawing the edges, 6,929 rectangles | 4,959 | 654 to 972 | compiled scan, shorter commands |
| votes, with clearing and the maximum | 1,663 | 220 | maximum by compiled scans; less work a vote |
| Hough space as grey | 2,163 | 16 | compiled: a 1 x 1 convolution |
| drawing the Hough space, 16,068 rectangles | 5,150 | 1,938 to 2,242 | compiled scan, shorter commands |
| **first image, all stages** | **16,767** | **3,974** | |
| peaks at threshold 100 | 1,684 | 10 | compiled scans |
| peaks at threshold 32 | 18,413 | 1,842 | the same, and fewer windows looked at |
| drawing 499 lines, 45,736 rectangles | 15,946 | about 6,350 | each run's end calculated, not searched for |
| host work, all events of a load | about 20 | about 40 | |
| redraw | 8 to 20 | 8 to 20 | |

A range covers runs with and without a garbage collection. The last peaks and
lines rows are taken together in the new version; the peaks were timed alone.

Contour on `leaf`: reading 440 to 700 ms, thresholds, scans and border about 30, trace
104, drawing 170 to 240. The release is within a few percent of that except
for the four edge scans, 6.3 ms then and 3.2 now.

**The bottleneck was not Glon's compiled code, the host or the drawing backend.**
It was loops over every pixel that ran as ordinary Glon because the code space
was full. In a simple loop an
element costs 0.06 to 0.1 us compiled and 22 to 61 us as ordinary Glon.
A round of `loop/for` costs about 22 us before its body does anything, a round
of `loop/until` about 12 us, and an addition about 1 us.

**What is left is drawing:** about 2.9 of the 4.0 seconds, at about 120 us a
rectangle, nearly all of it Glon writing the commands as text.

## Where the code space goes

A masm word costs permanent cells: 2 for an instruction with a number or a host
operation, 1 for the rest. All masm routines of an application together, without `matrix/poke`:

| | Contour, release | Now | Line detection, release | Now |
|---|---:|---:|---:|---:|
| reading variables (3 cells each) | 237 | 258 | 261 | 264 |
| taking in parameters (7 cells each) | 161 | 182 | 147 | 203 |
| arithmetic and comparisons | 134 | 130 | 156 | 164 |
| numbers | 74 | 72 | 82 | 76 |
| setting variables (3 cells each) | 69 | 74 | 86 | 83 |
| jumps and tests | 66 | 76 | 75 | 60 |
| returning (15 to 19 a routine; 17 to 21 before) | 76 | 68 | 57 | 68 |
| reading and writing elements | 12 | 16 | 10 | 16 |
| **total** | **829** | **872** | **874** | **930** |

So more than a third goes on moving values between variables and the stack, and
entering and leaving takes more than a quarter. The cause is S1 as it is meant to be:
a stack machine with no swap, no registers and no instruction that takes a
variable. A masm word also cannot call another one, so nothing is shared
between routines: each repeats its own loop, entry and return.

There are 935 cells. Contour uses 918 with `matrix/poke` and leaves 17, line
detection uses 930 and leaves 5. That is less room than the release left (60
and 15). It is used for more: no loop over all pixels is ordinary Glon now.

## What was done

1. **Fewer, more general routines.** In line detection, four masm routines do
   the work of ten routines, seven of which were ordinary Glon. `cv/convolve` has RedCV's own factor and delta, so a
   1 x 1 kernel gives the threshold, the grey picture, scaling and clearing.
   `cv/scan` finds the first element outside a range in a window: the runs
   to draw, the maximum, the candidates and the 9 x 9 test for a peak.
   Contour's four edge scans are one call each of the same routine.
2. **The vote loop.** What is the same for every pixel is worked out once an
   angle, in the same whole numbers, so the sums are identical.
3. **Peaks.** A cell cannot be a peak if the one before it is larger. If a
   larger one follows within 4, none between can be a peak, and the search goes on
   from there. RedCV looks at all 81 cells each time; the answers are the same.
4. **The compiler.** A remainder operator, `//`. One jump a loop round instead
   of two. `and` and `or` in a condition stop when the left side decides. Shorter
   jumps (4 cells, were 5) and returns (15, were 17), and values just stored
   are reused. On the release's sources alone this saves 16 of
   875 and 27 of 920 cells, and 7 to 14 percent in the convolution. It makes
   no visible difference to the whole: the routines do.
5. **Drawing.** The node and colour are written as one ready text, and up to 60
   rectangles go in one command batch. The number of rectangles is the same.
6. **Matrices** are copied from one blank instead of doubled up one by one.

## Keeping the window responsive

The work was already cut into steps, but the host runs a step asked for with
`next` straight after the last, before it looks at the mouse again. So the
window was held until the last step was done.

Now the steps are grouped into turns of about 0.4 s. Within a turn they follow
by `next`. The next turn waits for `view-tick`, the window's clock, which comes from
the main loop after the mouse, the keyboard and a redraw. This needs nothing new
from the host.

- The window opens before the first image is loaded.
- Lines appear as they are found.
- A new threshold or contrast during the work starts that part again; a request that
  has to wait for another part is remembered; Load starts over.
- The longest time without an answer was 0.8 s for line detection and 0.8 s for contour,
  where it is reading the file.

`tests/turns_test.c` runs the program's own loop, measures this, presses
buttons in the middle of the work, and checks that the window ends the same as
when they are pressed one after the other.

## Architectural limits, with proposals

None of these was changed or worked around. Each needs a decision, because
each touches the host, the Intent stack or a profile.

| Limit | What it costs here | Proposal |
|---|---|---|
| **No pixel surface.** An image is thousands of rectangles, each a line of text | about 2.9 s of the 4.0 s, and most of Get Lines | A View command `draw-pixels node x y w h values`, which takes a string of one grey or palette value a cell by reference, as batches are already passed. Two calls would replace 23,000 rectangles. And a `draw-line` command: the backend has the operation already, Glon has no word for it |
| **`next` is run before the mouse is looked at.** Work can only give way at `view-tick`, at most every 500 ms | about 0.5 s of waiting in a load, and turns whose length is a guess | The host returns to its loop once `next` steps have used, say, 30 ms, and goes on after the events. Applications would need no change |
| **Glon cannot read a clock** | the cost of a step is a constant measured on one computer; a slower one has longer turns | `view-tick` carries the milliseconds since the window opened |
| **`file read` sends a whole file in one go** | 0.5 to 0.8 s in which the window does not answer | The same time limit as for `next`, between lines |
| **Code space.** 935 cells, and no sharing between masm words | the trace, the peak logic and all drawing stay ordinary Glon | (a) `CODE_CAP` is a profile setting: 18,432 instead of 17,408 would give about 1,000 more cells for about 10 levels of recursion. (b) Calls between masm words, which would share loops and entries |
| **Garbage collection stops everything**, about 0.3 s each time with the Intent stack loaded | 2 or 3 in a load; part of the 0.8 s above | Only noted. A change here is in the runtime |

The first two would do the most. By the figures above a pixel surface would
take line detection's load from about 4 s to about 1 s. That is an estimate,
not a measurement.

## How to repeat it

    ./check.sh                  # builds, compares with RedCV, presses buttons in the middle of the work
    tests/check-notation.sh     # contracts, both compiler targets, times a routine
    build/profile ../.. experiments/glon-cv/hough_app.glon \
        experiments/glon-cv/images/square.pgm "Get Lines" thresh 32
