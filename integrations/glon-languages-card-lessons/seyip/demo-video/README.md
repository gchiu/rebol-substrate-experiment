# Seyip demonstration video — course configuration (GL-LANG-SEYIP-04)

Course-specific files for the private Seyip demonstration (2:58). The reusable
workflow scripts (asr.py, subchk.py, onset_check.py, encode.sh) and the procedure
are in `tools/demo-video/` on branch `tools/demo-video-workflow` (`0ffaba95`).

| File | What |
|---|---|
| `narr-script.json` | the 13 narration lines |
| `tts-seyip.py` | tts.py plus a phoneme fix for "Seyip" (say-yip) |
| `capture-seyip.py` | capture of the Seyip lessons (the in-app narration is not used) |
| `compose-seyip.py` | the timeline: stills, narration and the native speaker's recordings |

The capture reads the preview URL from `GLON_DEMO_URL` (and optional login from
`GLON_DEMO_USER` / `GLON_DEMO_PASS`); this production used a loopback copy of the
tested build through an SSH tunnel, so no login was needed.

**The video is private.** It uses the native speaker's recordings and must not be
published until their written consent has been obtained. The video files are not in Git.
