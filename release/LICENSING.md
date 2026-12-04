# Licensing and provenance audit: Glon v0.2.0-rc.1 (for the owner's decision)

**Decisions (owner, 2026-12-05):**
1. The original Glon source is licensed under **Apache License 2.0**,
   subject to final provenance verification. `LICENSE` (the canonical text)
   and `NOTICE` are added on `release/v0.2.0`.
2. The AI-generated images in `demos/kaka/assets/` are **excluded** from
   the grant until the AI-generation terms that apply to them are verified
   (`demos/kaka/assets/ASSETS-STATUS.md`).
3. Any WASM/JS release package must carry the Emscripten notices, which
   are in `release/licenses/emscripten-6.0.9/`.

Remaining before the tag: the owner's final provenance verification,
including the AI-tool output terms for code (item 1).

The audit was run on 2026-12-05, branch `design/gpk-2-build-config`, 4,452
tracked files. Its method:
- the git history (authors and co-author trailers);
- tracked binaries, fonts and images;
- licence and copyright text anywhere outside `third_party/`;
- a search for code copied from REBOL sources.

This is an engineering record, not legal advice.

## 1. Findings

| # | Item | Finding | Effect on licensing the Glon source |
|---|---|---|---|
| 1 | Authorship | All 497 commits carry one human author identity (the repository owner). 161 carry a Claude Opus co-author trailer and 2 a Claude Sonnet one. Other AI agents may have contributed without a trailer (the repository has agent instructions for several tools). | The owner should confirm that the terms of every AI tool used allow the outputs to be licensed. Otherwise there is no third-party contributor to ask. |
| 2 | CivetWeb 1.16, `third_party/civetweb/` | MIT, vendored unmodified, with LICENSE.md and CREDITS.md | Compatible with Apache 2.0 and MIT. Keep its notice; it stays under MIT. |
| 3 | OpenSSL 3 (system or bundled DLLs) | Apache 2.0 | Compatible |
| 4 | libcurl (`net`, system, dynamic) | curl licence (MIT/X style); not bundled | Compatible; note added to the third-party notices |
| 5 | KaTeX, `experiments/glon-latex/web/katex/` (JS, CSS, fonts) | MIT, with LICENSE and VENDOR.md | Compatible; keep its notice. Experimental, not in packages. |
| 6 | Emscripten outputs: `docs/glon.js`, `docs/demo.js`, `standalone/glon.js`, `web/demo.js` and the tracked `.wasm` files | Generated. They contain Emscripten runtime and library code (Emscripten is MIT/UIUC; its libc is musl-derived, MIT; compiler-rt and libc++ are Apache 2.0 with the LLVM exception). | Compatible, but published WASM and JS builds should carry an Emscripten notice. **Not yet in the notices: open item.** |
| 7 | **Kaka demo images**, `demos/kaka/assets/` (8 files named "ChatGPT Image …", "Moonlit Skull Cave Adventure.png", "vector-trench-cockpit.png") | AI-generated images carrying C2PA content credentials. The alpha.2 LICENSING said "no third-party images", which this contradicts. | **Open:** decide whether these images may be licensed with the source, should be licensed separately (for example CC BY 4.0, or marked as having no licence), or should be left out of releases. |
| 8 | REBOL heritage | Glon is a REBOL-family design. No REBOL source was found copied (the only match is a docs table titled "Coming from Rebol or Red"). REBOL/Core binaries in the owner's working copy are untracked. | No effect. Do not commit REBOL binaries. |
| 9 | Beer2 reconnaissance (2026-12-05) | Beer2 is GPL v2 or later; none of its code is in this repository | If it is ported later, a GPL-derived port could not be offered under Apache 2.0 alone. Decide before any porting. |
| 10 | MinGW-w64 runtime | licence text in `ci/licenses/` and included in Windows packages | Compatible |
| 11 | Python, Jupyter and Julia | dependencies are only named (requirements), not vendored | No effect |

## 2. Licence options (for the owner's decision)

| Option | For | Against |
|---|---|---|
| **Apache 2.0** (proposed) | An explicit patent grant; the same licence as OpenSSL 3 and REBOL 3; the NOTICE mechanism suits vendored code; widely accepted | Not compatible with GPLv2-only code (GPLv3 is fine); a little more paperwork (NOTICE, change statements) |
| MIT | The simplest; the same as CivetWeb, curl and KaTeX; compatible with everything | No explicit patent grant |
| Apache 2.0 OR MIT (dual) | Users choose; common in the Rust ecosystem; keeps the patent grant available | Two texts to maintain; contributions must be dual-licensed |
| MPL 2.0 | File-level copyleft: changes to Glon files stay open, while embedders can stay proprietary | Less familiar; may deter some embedders |

## 3. Before a licence is added (whichever is chosen)
1. Decide item 7, the Kaka images.
2. Confirm item 1, the AI-tool output terms.
3. Add the licence file. For Apache 2.0, also add a `NOTICE` that names
   CivetWeb, OpenSSL and KaTeX, plus Emscripten for WASM artifacts.
4. Add Emscripten notices for the published WASM and JS (item 6).
5. Update `release/THIRD-PARTY-NOTICES.md`, the release manifest and the
   package documents.
