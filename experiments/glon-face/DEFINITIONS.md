# Why the automatic and the exact points differ

29 December 2026. `tests/definitions.py` makes every number here (`results/definitions.txt`).
Nobody marked anything: the references are the renderer's exact points (68-point scheme) and its masks.
**Nothing was corrected:** no landmark, measurement or constant of the application was changed.

20 rendered faces within 15 degrees of the front. Units: percent of the distance between the
outer eye corners ("eyes"). Intervals are 95 %, with faces as the unit.

## Left out

Decided from the picture and the masks, before any error was computed and without using the detector:
a point is not used where hair, beard, glasses, clothing or headwear fills a quarter of its surroundings, where the
picture is too dark or flat to show anything, or where the eye is closed.

| Point | Used, of 20 | Why not |
|---|---:|---|
| nose wings, subnasale | 20 | |
| eye corners | 19 | glasses |
| corners of the mouth | 18 | beard |
| nasion | 17 | too dark, glasses |
| upper lip | 15 | beard |
| chin | 12 | beard, clothing |
| edge of the face, right / left | **8 / 9** | hair |

Both edges of the face can be seen in 2 faces only. **Face width, and so height / width, cannot be judged
with these pictures.**

## Point by point

| Point | Automatic minus exact | Verdict |
|---|---|---|
| Nose wing | 1.9 out, 4.3 up | **Another definition.** The scheme marks the lower end of the wing, where it joins the lip; ours is the widest place, higher up. Mesh point 64 fits theirs better in all 200 random halves. For a *width* ours is the right one: measured against the outline of the nose it is 0.7 outside on each side, theirs 1.2 inside |
| Edge of the face | 3.3 out, 12.7 down | **Another definition.** The scheme marks the top of the jaw line; ours lies lower on the outline. Neither is defined as the widest place of the face |
| Inner eye corner | **3.5 in** (3.1 to 3.9), 0.8 down | **Not settled.** The exact point lies 2.2 past the end of the visible eyeball, ours 5.6. Both schemes mean "the inner corner". No mesh point is the exact one: the best are on the lower and on the upper lid, chosen half the time each. In the close-ups ours is at the corner in some faces and on the skin beyond it in others. So part may be definition (the end of the opening, or the corner behind the tear duct) and part error |
| Outer eye corner | 1.5 out | **Error, small.** The exact point is at the end of the visible eye (0.1), ours 1.6 outside |
| Subnasale | 2.8 up | **Error, or no such mesh point.** The exact point is at the lower edge of the nose (0.5), ours 2.3 above, on the septum. The next mesh point down (164) misses to the other side by as much |
| Nasion | 2.7 down | **Not settled.** A soft place without an edge; no mesh point fits better |
| Chin | 3.1 down | **Not settled.** The neck's edge in the masks is no witness (it varies by 11). The exact point is on the 3-D chin, not on its outline |
| Upper lip | 0.7 up (-0.1 to 1.6) | agree |
| Corner of the mouth | 0.2 (-0.5 to 1.1) | agree |

"No other mesh point fits better" was tested by choosing the best of 468 points on half of the faces
and judging it on the other half, 200 times.

## Measurement by measurement

| | Exact | Bias | Where it comes from |
|---|---:|---:|---|
| Inner intercanthal | 47.2 | -6.9 (-7.8 to -6.1) | the two inner corners, equally |
| Outer intercanthal | 100 | +3.0 (1.9 to 4.1) | the two outer corners |
| Fissure length, right / left | 26.3 / 26.7 | +5.1 / +4.9 | two thirds the inner corner |
| Fissure slant, right / left | 2.3 / 2.4 degrees | +2.1 / +2.0 degrees | half the inner corner too low, half the outer too high |
| Nose width | 43.9 | +3.7 (1.9 to 5.6) | definition. Against the outline of the nose: about +1.4 |
| Nose height | 60.8 | -5.5 (-7.0 to -3.7) | half nasion, half subnasale |
| Philtrum | 14.9 | +2.3 (1.5 to 3.1) | subnasale too high. **15 % of the length itself** |
| Mouth width | 58.5 | -0.5 (-2.2 to 1.0) | none found |
| Nasion to chin | 132.6 | +0.1 (-1.7 to 1.7) | **two errors that cancel:** both points are about 3 too low |

These differ from the first evaluation (`README.md`) in two ways: covered points are left out, and
lengths are divided by the *exact* eye width, so that an error in the eye width does not leak into the others.
The mouth's earlier bias of -2.1 came from both.

## Does it depend on our choices?

No. Google's whole MediaPipe package gives the same offsets to 0.1, so `detect.py` is not the cause.
Leaving nothing out changes them by at most 0.2, and the inner corner is 3.3 to 3.5 in either half
of the faces and within 8 degrees of the front.

## Why there is no correction

- For the eyes and the nose's base, a constant could be fitted. It would tie the program to
  one renderer's idea of an eye: the masks do not mark a tear duct, and nothing here says
  that real eyes need the same constant.
- Mesh point 64 for the nose wing would agree better with the reference and measure the nose's width worse.
- The offsets are steady, so *comparing* two pictures taken the same way suffers less than the *value* of one.

So a value from this program is a "mesh" measurement. It must not be set beside published norms, which
use points placed by hand on people.

## What would settle it

An expert's points on real, authorised photographs, for the inner eye corner first, then
subnasale, nasion and chin. The marking mode (`start.ps1 -Mark`) is kept for that and parked until then.
