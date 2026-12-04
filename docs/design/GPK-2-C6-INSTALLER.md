# GPK-2 C6 revision 3: an installer-style distribution selector (proposal, for review)

Status: **approved and implemented** (with Glon Standard kept as files + HTTPS server, per review).
**RC1 change (owner decision B2, 2026-12-05):** Glon Standard is now the
validated general-purpose configuration, `general` + `file loop` + the Standard
libraries + `json`, with no HTTPS server (Glon Services has it). The screens and
tables below show the original C6 contents. It follows hands-on testing
of the C6 usability revision (`a5da3a3f`, run 46824875584). That menu
exposes engineering choices too early. The default experience becomes a
short list of ready-made **Glon distributions** plus **Custom build**.
Everything that exists today is kept, and moves behind Custom build:
- the validator, budgets and manifests;
- the presets, help and cache;
- the whiptail/dialog/plain interfaces.

No runtime, frozen-S1, View or Worlds change. No change to build
semantics, the catalogue or the `glon.config` format.

## 1. The interaction flow

```
make menuconfig
  │
  ▼
┌─ 1. Choose a Glon distribution ─────────────────────────────┐
│  Minimal Glon · Glon Standard · Glon Intent · Glon Services │
│  Glon Worlds · Glon Games · Glon WASM · Custom build       │
└─────────────────────────────────────────────────────────────┘
  │ a distribution                          │ Custom build
  ▼                                         ▼
┌─ 2. About this distribution ──────┐   ┌─ Custom build ─────────────────┐
│ what it is (3-5 lines)            │   │ today's full menu (C6 rev. 2): │
│ availability                      │   │ start from a preset, target,   │
│ what it contains (one line each)  │   │ memory, features, libraries,   │
│ this computer: ready / missing X  │   │ code space, review, advanced,  │
│ (HTTPS warning when it serves)    │   │ help; Save, Build              │
│        < Build >   < Back >       │   └────────────────────────────────┘
└───────────────────────────────────┘
  │ Build (only when available and this computer has what it needs)
  ▼
 3. Save glon.config (ask first if it would replace a different saved one)
 4. Leave the dialog screen; run, in the terminal, one serial build:
        make CONFIG=glon.config config-check config-build
 5. Result summary: success or failure, what was built, where, the
    manifest record, the code space, and how to run it
```

There are three screens on the ready-made path: choose, read, Build. A
ready distribution chooses its target, capabilities, libraries and memory
profile itself. Only Custom build shows manual choices.

## 2. Screen 1: Choose a Glon distribution

whiptail on an 80 x 24 terminal; dialog and plain show the same items.

```
 Glon build selector                                     glon.config: none yet
┌──────────────────────── Choose a Glon distribution ─────────────────────────┐
│ Pick what you want to build.  Each ready distribution is a tested           │
│ combination; you can read about it before building.                         │
│                                                                             │
│   minimal    Minimal Glon     the language on its own             Ready     │
│   standard   Glon Standard    files and HTTPS, everyday use       Ready     │
│   intent     Glon Intent      declarative native GUI     Not yet integrated │
│   services   Glon Services    HTTPS services, larger memory       Ready     │
│   worlds     Glon Worlds      development runtime    Ready (development)    │
│   games      Glon Games       native games               Not yet integrated │
│   wasm       Glon WASM        Glon in a web browser               Ready     │
│   custom     Custom build     choose everything yourself                    │
│                                                                             │
│                     <Select>                    <Quit>                      │
└─────────────────────────────────────────────────────────────────────────────┘
```

- **Availability** is one of:
  - **Ready**;
  - **Ready (development)** for Worlds;
  - **Not yet integrated** for Intent and Games.

  Whether *this computer* can build a ready distribution is shown on the
  next screen, not here, so the list appears instantly.
- **Default highlight:**
  - with an existing `glon.config` that equals a distribution, that
    distribution;
  - with one that does not, **Custom build**, labelled "(your saved
    configuration)";
  - otherwise **Glon Standard**.
- **Quit** leaves without writing anything.

## 3. Screen 2: About a distribution (Build / Back)

Each page has the same short structure:
1. what it is (3–5 lines);
2. availability;
3. what it contains, in plain words;
4. this computer's readiness;
5. the HTTPS warning, when the distribution serves HTTPS.

The buttons are **Build** and **Back**. For a distribution that is not
integrated, or when something is missing on this computer, there is only
**Back** (and the page says why).

**Example: Glon Standard, ready, everything present**
```
┌────────────────────────────── Glon Standard ──────────────────────────────┐
│ The everyday command-line Glon.  Run Glon programs that read and write    │
│ files and that serve web pages over HTTPS on your own machine.            │
│                                                                           │
│ Availability   Ready: a tested combination                                │
│ Contains       the glon command; file access; an HTTPS server;            │
│                the standard Glon libraries; 64K reference memory          │
│ This computer  ready to build (C compiler, make, OpenSSL 3 found)         │
│                                                                           │
│ ! HTTPS is experimental: do not expose it to the public internet.         │
│                                                                           │
│                    < Build >                 < Back >                     │
└───────────────────────────────────────────────────────────────────────────┘
```

**Example: something missing on this computer**
```
│ This computer  cannot build yet: OpenSSL 3 development files not found    │
│                Install them with:  sudo apt-get install libssl-dev        │
│                                                                           │
│                                 < Back >                                  │
```

**Example: Glon Intent, not yet integrated**
```
┌─────────────────────────────── Glon Intent ───────────────────────────────┐
│ Glon's declarative native GUI: a Glon program describes what a window     │
│ shows and how it responds, and the native host draws it.                  │
│                                                                           │
│ Availability   Not yet integrated.  Intent is developed on the Glon View  │
│                branch and will be offered here once that branch is        │
│                integrated and tested (GPK-2 C7).  It cannot be built from │
│                this menu yet.                                             │
│                                                                           │
│                                 < Back >                                  │
└───────────────────────────────────────────────────────────────────────────┘
```

**Glon WASM** has one extra line, because it consists of four browser
modules. The page shows a small choice (Standalone is the default), then
Build / Back:
```
│ Module   (*) Standalone   ( ) Shop   ( ) Live-translate   ( ) Kaka game   │
```
This is a dialog/whiptail radiolist above the two buttons, or a numbered
choice in the plain menu.

## 4. The distributions

Every ready distribution is exactly one existing validated preset in
`config/presets/`. Nothing new is validated, and every entry checks VALID,
SUPPORTED, as today.

| # | Distribution | Availability | Preset (target · memory · features · libraries) | Evidence |
|---|---|---|---|---|
| 1 | Minimal Glon | Ready | `minimal`: native-cli · constrained · none · none | make test, smoke, conformance |
| 2 | Glon Standard | Ready | `standard`: native-cli · constrained · file http · none | https-g3-test |
| 3 | Glon Intent | **Not yet integrated** | none (help only) | none on this branch |
| 4 | Glon Services | Ready | `services-web`: native-cli · server · file http · none | https-g3a-test |
| 5 | Glon Worlds | **Ready (development)** | `worlds-base`: native-cli · server-https · file http task loop · json web · `-O2` | verify-base, tag glon-worlds-dev-base-1 |
| 6 | Glon Games | **Not yet integrated** | none (help only) | none on this branch |
| 7 | Glon WASM | Ready (needs Emscripten 6.0.9) | `wasm-standalone` (default), `wasm-shop`, `wasm-live`, `wasm-kaka` | wasm-validation.sh |
| 8 | Custom build | | the full C6 menu | |

The other presets (files only, tasks and loops, large data, the G3 HTTPS
application) stay available under **Custom build → Start from a ready-made
configuration**. They are not on the first screen.

### 4.1 Page texts (drafts)

- **Minimal Glon** (Ready).
  - *About:* The Glon language on its own: run Glon programs from the
    command line, with no file, network or task features. It uses the 64K
    reference memory, the size every Glon program must work in. Smallest,
    and the reference for portability.
  - *Contains:* the glon command; the core Glon libraries; 64K reference
    memory.
- **Glon Standard** (Ready).
  - *About:* The everyday command-line Glon. Run Glon programs that read
    and write files and that serve web pages over HTTPS on your own
    machine.
  - *Contains:* the glon command; file access; an HTTPS server; the
    standard Glon libraries; 64K reference memory.
  - *Warning:* HTTPS.
- **Glon Intent** (Not yet integrated).
  - *About:* Glon's declarative native GUI: a Glon program describes what a
    window shows and how it responds, and the native host draws it.
    Developed on the Glon View branch; offered here once that branch is
    integrated and tested (GPK-2 C7). On Linux it will need SDL2, cairo,
    pango and libjpeg.
  - *Build:* not available.
- **Glon Services** (Ready).
  - *About:* Glon for web services: an HTTPS server with file access, with
    the larger server memory (a big data heap and program loader), as
    tested by the G3A server tests.
  - *Contains:* the glon command; file access; an HTTPS server; server
    memory.
  - *Warning:* HTTPS.
- **Glon Worlds** (Ready, development).
  - *About:* The Glon Worlds **development runtime**: files, HTTPS, tasks
    and loops, with the JSON and web libraries, built optimised (`-O2`), on
    the server-https memory profile. Use it to develop Worlds applications.
    **It is not the deployable Glon Worlds W5.7 server**, and modules of
    the full server that are not integrated here are not included.
  - *Contains:* the glon command; file access; HTTPS server; tasks; loops;
    JSON and web libraries; server-https memory.
  - *Warning:* HTTPS.
- **Glon Games** (Not yet integrated).
  - *About:* Glon's native games have their own host programs and branches
    and cannot be built from this menu yet. The Kaka game's browser module
    is available under Glon WASM.
  - *Build:* not available.
- **Glon WASM** (Ready).
  - *About:* Glon in a web browser: a WebAssembly module on the 64K
    reference memory, with the browser page providing everything outside
    Glon. Choose the module: Standalone, Shop, Live-translate or Kaka game.
  - *Contains:* one `.wasm` module.
  - *This computer:* needs Emscripten 6.0.9; if `emcc` is missing or
    another version, the page says so, with the install steps.
- **Custom build.**
  - *About:* Choose everything yourself: target, memory size, built-in
    host features, Glon libraries, compiler flags and dependencies, with
    the same validation and code-space checks.

**The HTTPS warning** (one line on the page; the full text from
`config/help/warning-https.txt` in the build summary and in Custom →
Review):
> ! HTTPS is experimental: do not expose it to the public internet.

## 5. Build, then the result

- **Before saving:**
  - the page's readiness line comes from the validator with host probes
    (`check --config <preset>`), so a missing dependency is caught there,
    with its fix;
  - a ready distribution is always VALID, SUPPORTED (enforced by test), so
    no invalid save is possible on this path.
- **Saving:** Build writes `glon.config` (or `MENUCONFIG_FILE`) with the
  preset's keys in the existing format. If a different `glon.config`
  exists, the menu first asks: "Replace your saved configuration (Custom:
  …)?" (No by default).
- **Building:** the menu closes the dialog screen and runs exactly one
  serial build in the terminal:
  ```
  make CONFIG=glon.config config-check config-build
  ```
  - output streams to the terminal and to `build/menuconfig/build.log`;
  - it uses no `-j`, the same as typing the command yourself;
  - Ctrl-C stops it, and leaves `glon.config` saved.
- **Result summary**, printed in plain text, so it works on any terminal:
  ```
  Glon Standard: built.
    glon               ./glon  (and ./glon-lib/)
    manifest           build/config/5b1c…/manifest.glon  (record: reproducible)
    code space         2,194 cells free  (config-check: RESULT=ok)
    run it             ./glon your-program.glon
  ! The HTTPS server is experimental: do not expose it to the public internet.
    (full warning text follows)
  Configuration saved in glon.config; change it with: make menuconfig -> Custom build
  ```
  - WASM: the `.wasm` path instead of `./glon`, and "load it from a web
    page".
  - On failure: the last lines of the log, the log's path, and "nothing
    was installed or deleted; glon.config is saved".
- **Unchanged:** validation, budgets (`config-check`), manifests and
  reproducibility (`config-build`) are exactly today's, because the build
  *is* today's `make CONFIG=… config-check config-build`.

## 6. Custom build

Custom build opens today's C6 revision-2 menu, unchanged except for:
- **Build:** a "Build now" item next to Save (save, then the same serial
  build and summary as in section 5);
- **Back:** a "Back to the distributions" item;
- **Back title:** "Custom build".

It keeps, as they are:
- the presets ("Start from a ready-made configuration", all 12);
- memory profiles with fit verdicts;
- host features and libraries as checklists with help;
- code space in detail;
- Review with the HTTPS warning and limitations;
- Advanced: CFLAGS, dependencies, DEPS, platform, raw validator output;
- the cache.

Opening Custom with an existing `glon.config` loads it, as today.

## 7. Headless VPS and scripting

- **Over SSH:**
  - whiptail works in any SSH terminal;
  - without whiptail or dialog, and with stdin/stdout not a terminal, the
    plain numbered menu is used automatically (`MENUCONFIG_UI=plain`
    forces it);
  - the plain flow is the same three steps.

  ```
  Glon build selector (glon.config: none yet)
  == Choose a Glon distribution ==
     1) minimal    Minimal Glon     the language on its own          Ready
   * 2) standard   Glon Standard    files and HTTPS, everyday use    Ready
     3) intent     Glon Intent      declarative native GUI           Not yet integrated
     ...
     8) custom     Custom build     choose everything yourself
  Choose a number or name (Enter = quit): 2

  == Glon Standard ==
  The everyday command-line Glon. ...
  Availability   Ready: a tested combination
  ...
  Build or back? [b/B = build, Enter = back]: b
  ```
- **Non-interactive** (proposed; see question 4):
  `make menuconfig DIST=standard BUILD=1` would do the same as choosing
  Standard and Build, without screens, for provisioning a VPS. The
  existing `make CONFIG=config/presets/standard.config config-build`
  already works and stays.

## 8. What changes and what stays

| | Change |
|---|---|
| New | `config/distributions/*.dist` (KEY=VALUE; the menu reads it, the validator does not): `NAME TITLE ORDER STATE PRESETS SUMMARY`, where `STATE` is `ready`, `development` or `not-integrated` and `PRESETS` is empty when not integrated. Page texts: `config/help/dist-<name>.txt`. |
| New | `scripts/glon-menuconfig.sh`: the distribution screen, the about-page with Build/Back, the build-and-summary step; Custom = today's menu, plus Build now and Back. |
| New tests | every ready distribution's presets check SUPPORTED; Intent and Games have no preset and no Build; the Worlds page says "development runtime" and "not the deployable Glon Worlds W5.7 server"; Build writes exactly the preset's keys and runs `config-check config-build` (on the runner); a missing dependency hides Build and shows the fix; replacing a different `glon.config` asks first; plain, whiptail stub, dialog stub, and the real whiptail/dialog on a pty, choose → Build. |
| Unchanged | the catalogue, the presets, the validator, the `glon.config` format, budgets, manifests, the cache, `make glon`, `make CONFIG=… config-build`, frozen S1, the runtime. |

## 9. Questions for review

1. **Build runs make.** Should Build run the build at once (proposed:
   serial, streamed, logged, with a summary)? Or should it only save
   `glon.config` and print the command?
2. **Glon Standard's contents.** Proposed: files and HTTPS on the 64K map
   (the validated `standard` preset). Or should Standard be files only,
   with HTTPS left to Services?
3. **Glon WASM.** Is one entry with a module choice (Standalone default)
   right, or should WASM be left to Custom build?
4. **Scripting.** Should the non-interactive `make menuconfig DIST=…
   BUILD=1` be added now, or later?
5. **Customise from a distribution.** Should the about page have a third
   button, "Customise…" (open Custom build pre-filled with that
   distribution)? Proposed: no, to keep Build / Back; Custom → Start from a
   ready-made configuration does the same.
