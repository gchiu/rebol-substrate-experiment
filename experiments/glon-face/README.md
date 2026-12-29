# Facial measurements in Glon: an experiment

Opens a photograph, finds 14 facial landmarks by itself, and shows 13
measurements in pixels, degrees and ratios. A wrong landmark can be put right.

**This is a measuring experiment, not a medical one.** It names no condition,
compares nobody with a norm, and must not be used for a diagnosis. It has been
tested on computer-made faces only, never on a photograph of a person.

## Who does what

| Part | Lines | What |
|---|---:|---|
| `metrics.glon` | Glon, 158 | **all the measuring**: distances, angles, midline, asymmetry, in whole numbers |
| `app.glon`, `mark.glon` | Glon, 420 | the window, in Intent: pictures, points, lines, corrections, saving; placing points by hand |
| `detect.py` | Python, 125 | prepares the picture for the networks and turns their output into points |
| `helper.py` | Python, 75 | lists the photographs and answers the window, through files in `work/` |
| Face Landmarker | external, 3.8 MB | **finds the landmarks**: two of the networks in Google's MediaPipe model (Apache 2.0) |
| LiteRT | external | Google's engine that runs them (Apache 2.0) |

S1, the runtime and the View host are unchanged. Nothing is sent anywhere: the
helper opens no network connection.

## Set up and start (Windows 11 with WSL)

    python -m venv D:\glon-tools\face\lite
    D:\glon-tools\face\lite\Scripts\python -m pip install ai-edge-litert==2.5.0 pillow==13.0.0

and `face_landmarker.task` (float16) in `D:\glon-tools\face\models`, from
https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task
(SHA-256 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`). Then

    powershell -ExecutionPolicy Bypass -File start.ps1 -Photos FOLDER

Choose a photograph, press Open. Press a point, or "Next point", to see it
enlarged; press its right place there, or use the arrows. "Save points" writes
`work/NAME.marks`, a text file in tenths of a pixel.

### Placing the points by hand (parked)

Kept for a later check by an expert; nothing here depends on it.

    powershell -ExecutionPolicy Bypass -File start.ps1 -Photos FOLDER -Mark

shows no automatic points and no measurements. The line at the bottom names the point to place.
Press its place on the photograph, then its exact place in the enlarged view, then "Next point";
after 14, "Save points" writes `work/NAME.hand`. "Undo all" does nothing here: place a point again
instead. `tests/compare_hand.py` sets these points beside the detector's and the exact ones, and says how long
the marking took.

## The measurements

| | From | Unit |
|---|---|---|
| Inner, outer intercanthal | the eye corners | px |
| Fissure length, right and left | inner to outer corner | px |
| Fissure slant, right and left | against the face's own horizontal; positive: outer corner higher | degrees |
| Nose width, height | wing to wing; bridge between the eyes to the base | px |
| Philtrum | base of the nose to the upper lip's edge | px |
| Mouth width | corner to corner | px |
| Face height / width | bridge of the nose to chin, by the widest points | ratio |
| Asymmetry | one side mirrored on the other: mean distance of 5 pairs | % of the outer intercanthal distance |
| Nose off midline | the nose's base from the midline of the pairs: a sign of turning | % of the same |

"Right" is the person's right. Every length is also shown divided by the outer
intercanthal distance. **There are no millimetres:** a photograph has no scale
unless something of known size lies in the plane of the face.

The face's horizontal is the sum of the vectors between five left-right pairs,
so a tilted head is not a slanted eye.

## Results

29 December 2026, Windows 11, Ryzen 5 7535U. The faces are Microsoft's
FaceSynthetics sample: 100 rendered people who do not exist, with the exact
place of 70 points. 20 of them look within 15 degrees of the camera; "near-frontal" means
those. Full tables: `results/`.

**The mathematics.** 400 made-up faces, turned, mirrored and scaled: Glon and a separate
floating-point version agree to 1 in the last digit kept (0.01 pixel, 0.01 degree,
0.001 of a ratio). 30 ms a face.

**The detectors,** on the 92 faces that MediaPipe itself finds:

| | Found | Pupils, median error | Mouth corners | Points for these measurements |
|---|---:|---:|---:|---|
| Face Landmarker | 92 | 2.3 % | 2.9 % | all 14 |
| YuNet (0.2 MB) | 92 | 7.5 % | 8.7 % | mouth width only |
| Classical (Haar cascades) | 34 of 100, both eyes | 3.5 % | none | none |

Errors are in percent of the outer intercanthal distance throughout. `detect.py` gives the same points as
the whole MediaPipe package to 0.8 px (median) on 512 px pictures.

**Automatic against exact,** near-frontal faces. Bias is a constant difference,
scatter what remains from face to face:

| | True | Bias | Scatter | Unit |
|---|---:|---:|---:|---|
| Inner intercanthal | 47.1 | **-8.0** | 2.1 | % of eyes |
| Outer intercanthal | 100 | +2.9 | 2.3 | % of true |
| Fissure length, right / left | 26.2 / 26.9 | +4.2 / +3.9 | 1.2 / 1.2 | % of eyes |
| Fissure slant, right / left | 2.9 / 1.7 | +1.6 / +2.4 | 2.0 / 2.1 | degrees |
| Nose width | 42.7 | +2.4 | 4.7 | % of eyes |
| Nose height | 62.6 | **-6.9** | 2.7 | % of eyes |
| Philtrum | 14.9 | +1.8 | 1.8 | % of eyes |
| Mouth width | 58.1 | -2.1 | 3.4 | % of eyes |
| Face height / width | 85.6 | -1.3 | 4.9 | % |
| Asymmetry | 11.8 | -1.6 | 1.3 | % of eyes |

**`DEFINITIONS.md` explains these differences** point by point, with covered points left out, and
replaces this table where they differ. In short: nose wing and face edge are other definitions, mouth and upper lip agree, the
inner eye corner is not settled, and nothing was corrected.

- The eye corners cause the largest bias. The pictures' own outlines of
  the visible eye say the outer corners are right; the inner ones lie 3.4 % further
  towards the nose than the exact points. Whether that is an error or the tear duct
  being counted in cannot be settled with these pictures.
- The nose's bridge and wings and the edges of the face are partly *defined* differently
  in the two schemes, so their bias is not all error. The points at the edges of the face are the
  worst: 14 and 19 % (median) from the exact ones.
- A philtrum of 15 with a scatter of 1.8 is uncertain by about an eighth.

**The same picture, changed.** Median movement of a point, percent of the eyes' width:

| Change | | Change | |
|---|---:|---|---:|
| twice the size | 0.1 | light from one side | 0.4 |
| half (eyes about 55 px wide) | 0.3 | noise | 0.9 |
| a quarter (27 px) | 0.9 | blur of 2 px | 1.1 |
| an eighth (13 px) | 2.6 | head tilted 10 / 25 / 45 degrees | 0.7 / 1.2 / 1.6 |
| a fifth as bright | 0.9 | tilted 90 degrees | 2.0, but 5 of 20 not found |

So it repeats well down to eyes about 55 pixels wide. Repeating well is not being right: the bias
above stays.

**A turned head is the main limit.** Turning a perfect face by computation:

| Turned sideways | Eye, nose and mouth widths | Face height / width | Asymmetry |
|---|---:|---:|---:|
| 5 degrees | -0.5 % | +0.7 % | +1.1 |
| 10 | -1.5 to -1.9 % | +2.3 % | +3.0 |
| 15 | -3.4 to -4.0 % | +4.7 % | +5.6 |
| 30 | -13 to -14 % | +19 % | +20 |

Looking up or down 10 degrees changes the slant of the eyes by 1.8 degrees.

**Cost.** Finding landmarks 15 ms; from the request to the answer 90 ms; the window looks for
the answer twice a second, so a face appears after 0.5 to 1 s. Helper: 0.7 s to
start, 58 MB at most, nothing measurable while idle. Window: 28 MB. Networks: 3.8 MB. The Python environment is 150 MB, most of it
LiteRT and NumPy.

## What one frontal photograph cannot give

- **Millimetres,** without a scale in the plane of the face.
- **Asymmetry of the face itself.** Up to 15 degrees the number follows the turning of the head
  (correlation 0.86). Two or three degrees, which nobody notices, are
  already as large as a slight asymmetry. The window warns when the nose is more than 6 % off the
  midline. That caught 62 of 63 faces turned beyond 15 degrees and wrongly
  warned for 2 of 19 within 10; the limit was chosen on these same faces.
- **Depth:** how far the nose stands out, the true length along a curved philtrum, the profile.
- **Height of the whole face:** the hairline is not among the points, so
  "height" begins at the bridge of the nose.
- **Slants under about 2 degrees,** and small differences in philtrum or nose width.

## What was not tested

- **Points placed by a person.** The reference is the renderer's exact points, which
  lie on the 3-D face and not always on its visible outline. The marking mode is
  ready for hand-placed references; so far only a test program has used it.
- Photographs of real people, children and babies, faces with unusual proportions,
  and lenses held close. The model may be worse there; it pulls faces towards
  those it has learnt.
- The same person photographed twice.

InfAnFace (410 pictures of babies, 68 points, https://arxiv.org/abs/2110.08935) addresses babies.
It was not used: no licence for the pictures or the model was found, and they show real children.

## Licences

The networks and LiteRT are Apache 2.0. The FaceSynthetics pictures are **not** here: their agreement
(R-UDA 1.0) allows non-commercial research only, for the pictures and for results made with them.
That covers `results/evaluation.txt`, `results/eye-outline.txt`, `results/definitions.txt` and `results/detectors.txt`; no part of
the application was made or tuned with the pictures except the 6 % limit of the warning. The Glon face
detector ported from RedCV was not used, as its licence is not settled.

## Tests

`build.sh` joins the Glon files. `tests/eval_test.c` drives the window in the unmodified
host (built like `experiments/glon-cv/tests/`). `tests/test_metrics.py` checks the mathematics,
`tests/evaluate.py`, `definitions.py`, `eye_outline.py` and `compare_detectors.py` make the tables.
