# Glon Languages student tutorial

The student guide served at `/student/tutorial.html` by the classroom player
(`learn.tungjung.nz`, currently accounts staging on port 9456) and the
curriculum preview (`preview.canto.tungjung.nz`, port 9466). Claude maintains
the guide, its screenshots and the walkthrough video; DeepSeek maintains the
player.

```
site/student/tutorial.html          the guide (one page for both sites)
site/student/tutorial/tutorial.css
site/student/tutorial/img/          35 screenshots (d* classroom desktop, m* phone, p01 preview)
site/student/tutorial/video/        walkthrough.mp4 (silent, 77 s), walkthrough.vtt, poster
tools/serve-local.sh                private local copy of the classroom player for capture
tools/capture.py                    screenshots + walkthrough frames, with disposable demo accounts
tools/make_video.py                 builds the MP4 and captions from the frames
tools/check_tutorial.py             checks the installed page (assets, layout, video, privacy)
tools/install.sh                    copies the guide into a web root (dry run by default)
TESTED-BUILD.json                   the builds and hashes the guide was tested against
```

## What it covers

Quick start; which site you are using; classroom sign-in and the teacher
privacy notice; preview learner profiles (New, Export, Import); choosing a
lesson; lesson cards (introduce, listen, recall, navigator, completion); audio
preferences; the four display modes and other display settings; the word panel
and character explorer; sentence-building cards; daily review (three card
kinds, ratings, Again after three cards, 30 cards or five minutes); cloud
saving (Synced., pending, restoring on another device); reading a card's
prompt (instruction, sentence, encouragement); phones.

The classroom and preview have separate account and progress instructions.
The guide describes the classroom build in `TESTED-BUILD.json`; anything that
exists only on the preview must be labelled as such.

## Regenerating

Needs Python 3.10+, Playwright with Chromium, ffmpeg with libx264, and a copy
of the deployed web tree and `app9457.glon` (for example copied from
`/var/tmp/glon-card-accounts-stage/`). Captures run locally, not on the VPS.

```
tools/serve-local.sh "$(mktemp -d)" /path/to/web /path/to/app9457.glon   # leave running
WORK=$(mktemp -d)
TUT_TEACHER_HEADER=1 TUT_WORK=$WORK \
TUT_PREVIEW_BASE=https://PREVIEW-HOST:9466 TUT_PREVIEW_USER=... TUT_PREVIEW_PASS=... \
  python3 tools/capture.py                     # about 15 minutes
python3 tools/make_video.py "$WORK" site/student/tutorial/video
```

`capture.py` writes into `site/student/tutorial/img/` (set `TUT_OUT` to write
elsewhere) and also produces a few shots the page does not use. If the local
headless Chromium lacks symbol fonts, point `FONTCONFIG_FILE` at a private
fontconfig that adds Noto Sans Symbols 2. After regenerating, bump
`tut-YYYYMMDD` in `tutorial.html` so cached browsers fetch the new assets.

`TUT_TEACHER_HEADER=1` only works against the local copy, which has no Caddy in
front. Against a real classroom site use `TUT_TEACHER_USER`/`TUT_TEACHER_PASS`
instead, and remove or disable the `demo.*` accounts afterwards.

## Deploying (needs approval; not done)

```
tools/install.sh /var/tmp/glon-card-accounts-stage/web            # dry run
tools/install.sh /var/tmp/glon-card-accounts-stage/web --apply
tools/install.sh /var/tmp/glon-fsi-preview-current --apply          # or the next preview release
python3 tools/check_tutorial.py https://HOST:PORT "$(mktemp -d)"   # CHK_USER/CHK_PASS for the preview
```

The guide needs no player change and no build bump. Preview releases are
copied from a prepared web root, so the guide should also go into whatever tree
the next preview release is built from, or the next release will bring back the
old guide. The old `tutorial/tutorial.mp4` and `tutorial/img/0*.png` files are
no longer linked and are moved into the backup folder by `install.sh`.

## When the player changes

The release policy (G13) treats any player interface change as making the guide
stale. Rerun the capture against the exact new classroom build, review the
contact sheets and video frames, rerun `check_tutorial.py`, update
`TESTED-BUILD.json`, and bump `tut-YYYYMMDD`.

`tests/tutorial.js` (DeepSeek, cc9bd3d) is the release test for this guide.
Its required-section list must match the guide's headings: for pilot-06 the
entry "Coming to the classroom" becomes "Reading the prompt". For pilot-11 (tut-20261216a) the guide adds
"Your password"; add it to the list when the test is next updated. It waits only
1.2 s for images, so run it close to the server (not over an SSH tunnel).

The independent UI check of `player-ux-01` is
`tests/independent/glon-languages-acceptance/player-ux/`.
