# GPK-2 C6 usability refinement (proposal, for review)

Status: **proposal only.** Nothing here is implemented. It refines the C6 menu
(`make menuconfig`, `scripts/glon-menuconfig.sh`, verified in run
46817809874 on `892f0bcf`). It changes no build rule, no verdict and no file
format:
- the catalogue keeps its KEY=VALUE files;
- `glon.config` keeps its keys;
- the validator stays the only source of verdicts, fixes and code figures;
- manifests stay as C5.

No runtime, frozen-S1, Worlds or View change.

## 1. What is wrong today

1. **No explanation.** The screens name things (`constrained`, `file`,
   `strings-ext`, `CFLAGS`) but never say what they are. They do not say why
   one would choose them, or how a *capability* differs from a *library*.
2. **No starting point.** A new user must know which combinations are
   validated, and there is no way to tell an application that can be built
   now from one that still needs integration (Intent/View, Games).
3. **Raw budget.** "headroom: 1464 cells free of 20480 (reserved 512 +
   runtime 12945 + libraries 5559)" is accurate but has no interpretation.
4. **Advanced settings are mixed in.** CFLAGS, DEPS and PLATFORM sit beside
   the everyday choices.
5. **Wasted space.** The whiptail/dialog windows are mostly empty, and the
   description text is 3–4 lines.
6. **No summary of the binary.** Review prints the raw validator text, not
   what will be built.
7. **The profile screen is slow on WSL `/mnt/d`.** One `check` takes about
   0.85 s (it starts 47 `awk` processes over the 9p filesystem). The profile
   screen runs nine checks one after another (about 8 s), and every
   main-menu redisplay runs one more.

## 2. Principles kept from C6

- **The menu holds no rules.** Every verdict, fix and code figure still
  comes from `glon-config.sh check --format=kv`. Help text explains; it never
  decides.
- **Nothing changes silently.** Loading a starter replaces the selection
  only after the user chooses it, and confirms when there are unsaved edits.
  Unsupported choices stay as chosen and show their rule and fix.
- **The three interfaces stay equal.** whiptail, dialog and plain support
  the same screens. Anything one cannot do (for example, whiptail has no item
  help line) is done in a way all three support.

## 3. Proposed layout

### 3.1 Main menu (80 x 24 shown; the window grows with the terminal)

The **back title** (whiptail/dialog `--backtitle`; the first line in plain)
is a one-line status that is always visible:

```
 glon.config (modified) | native glon | server-https | VALID, SUPPORTED | code: 1,464 free
┌──────────────────────── Glon build configuration ─────────────────────────┐
│ You are building the glon command for Linux with file access, an HTTPS   │
│ server, cooperative tasks and loops, on the server-https memory profile.  │
│                                                                           │
│ Code space  [##########################........]  93% used, 1,464 free   │
│             Fits. Room remains for your program's own functions.          │
│ Problems    none                                                          │
│                                                                           │
│   start     Start from a ready-made configuration...                      │
│   target    What to build ................ native glon command            │
│   profile   Memory size and limits ....... server-https (application srv) │
│   caps      Built-in host features ....... file, http, task, loop         │
│   libs      Extra Glon libraries ......... json, web                      │
│   budget    Code space in detail...                                       │
│   review    Review configuration...                                       │
│   advanced  Advanced: compiler flags, dependencies, platform...           │
│   help      How this menu works                                           │
│   save      Save and exit                                                 │
│   quit      Exit without saving                                           │
│                       <Select>              <Back>                        │
└───────────────────────────────────────────────────────────────────────────┘
```

- The **opening sentence** is generated from the selection: the target's
  plain name, plus the capabilities' short names, plus the profile's label.
- **Problems** shows the validator's errors (`error`, then `fix:`) and
  warnings, up to the space available. A Review entry gives the full list.
- **Item labels use plain words** ("Built-in host features", "Extra Glon
  libraries", "Memory size and limits"). The catalogue term appears in each
  screen's help.

### 3.2 "Start from a ready-made configuration" (application presets)

Presets are grouped by **what you are building**. Each preset is marked
with one of two states, and the menu never blurs them:

- **ready**: a validated combination (`config/validated.list`, or a sample
  whose check is SUPPORTED). Choosing it fills in Target, Profile,
  Capabilities and Libraries, after a confirmation if there are unsaved
  edits. CFLAGS, DEPS and PLATFORM are kept unless the preset sets them.
- **needs integration**: the application exists elsewhere (another branch
  or host) but cannot yet be built through this configuration system.
  Choosing it shows its help page only. It changes no selection, cannot be
  saved, and is never called working until it has been integrated and
  verified.

**Memory stays independent.** A ready preset proposes a profile (the one
that was validated), and the user can change it afterwards on the Memory
screen. A preset is an application choice, never a memory size.

```
┌──────────────────── Start from a ready-made configuration ─────────────────┐
│ Choose what you want to build.  "ready" presets have been built and       │
│ tested; you can change anything afterwards (memory size included), and    │
│ the menu tells you if a change leaves the tested ground.  "needs          │
│ integration" presets are explained but cannot be built yet.               │
│                                                                           │
│   minimal    Minimal       command-line Glon, nothing extra     ready     │
│   standard   Standard      command line + files + HTTPS server  ready     │
│   services   Services      HTTPS application server...          ready     │
│   worlds     Worlds        Glon Worlds development base         ready     │
│   intent     Intent (View) declarative native GUI         needs integration│
│   games      Games         native game hosts              needs integration│
│   wasm       WASM          browser modules...                   ready     │
│   help       About presets                                                │
└───────────────────────────────────────────────────────────────────────────┘
```

The entries marked "..." open a short sub-list:

| Group | Preset | Selection (proposed profile) | State | Evidence |
|---|---|---|---|---|
| Minimal | minimal | native-cli, constrained | ready | make test, smoke, conformance |
| Standard | standard | native-cli, constrained, file http | ready | https-g3-test |
| Standard | files-only | native-cli, constrained, file | ready | io-file tests |
| Services | web-server | native-cli, server, file http | ready | https-g3a-test |
| Services | https-app | native-cli, constrained-notask, file http (the G3 HTTPS app) | ready | https-g3-test |
| Services | tasks | native-cli, server-https, task loop | ready | task-iter-cli-test |
| Services | large-data | native-cli, large (JSON work) | ready | json tests |
| Worlds | worlds | native-cli, server-https, file http task loop; LIBRARIES json web; CFLAGS -O2 (worlds-base sample) | ready | verify-base, tag glon-worlds-dev-base-1 |
| Intent (View) | intent | none yet; see 3.2.1 | needs integration | none on this branch |
| Games | games | none yet (games have their own hosts and branches, pre-C1 64K) | needs integration | none on this branch |
| WASM | wasm-standalone, wasm-shop, wasm-live, wasm-kaka | the four WASM targets at their fixed 64K profiles | ready | wasm-validation.sh |

`wasm-kaka` is the Kaka game *module for a web page*. It is listed under
WASM only, as a WebAssembly module, and the Games group is not presented as
working because of it.

#### 3.2.1 The Intent (View) preset, designed now, integrated in C7

**Intent is a host capability, not a memory profile.** When it is
integrated it becomes an option, like `http`: native GUI code compiled into
glon, with its own Glon libraries and host dependencies. The memory profile
remains a separate choice. On the View branch today:
- View builds with `view/Makefile` (hard-wired `MS1_FLAGS*`);
- it uses the desktop profiles (`desktop-256k`/`-1m`/`-4m`, provisional);
- it needs SDL2, cairo, pango and libjpeg through pkg-config;
- it loads its own Glon libraries (`block.glon`, `list.glon`, ...).

C7 would turn that into catalogue entries:
- an `intent` option with its libraries, `HOST_DEPS`, `PLATFORMS` and any
  `PROFILE_REQUIRES`;
- dependency entries for SDL2, cairo, pango and libjpeg;
- validated combinations once the View tests pass through
  `make CONFIG=...`.

Until then:
- **Catalogue:** no `intent` option, preset file or validated combination
  is added; the validator would rightly reject `CAPABILITIES=intent`.
- **Menu:** the preset is a help page only. It is shown in the list, marked
  *needs integration*, and choosing it changes nothing.
- **Code:** no View code, runtime or Makefile is touched.

**Help page: Intent (View), needs integration.**
> **Intent** is Glon's declarative native GUI. A Glon program describes
> *what* a window should show and how it responds (its intent), and a native
> host draws it, using SDL2, cairo, pango and libjpeg on the desktop.
>
> **Status: not yet buildable here.** Intent is developed on the Glon View
> branch and is built there by its own makefile. It will become a built-in
> host feature of this configuration menu once that branch has been
> reconciled and its tests pass through `make CONFIG=...` (GPK-2 step C7).
> Until then this entry only explains, and nothing about it is selected or
> saved.
>
> **When it arrives:** you will choose *Intent* as a host feature and choose
> the memory size separately. The desktop profiles (256K, 1M, 4M cells) are
> the expected choices, and the menu will check that your selection fits,
> as it does for every other feature. Building it will need the SDL2,
> cairo, pango and libjpeg development packages; the Dependencies screen
> will list any that are missing.

**Help page: Games, needs integration.**
> Glon's games currently have their own host programs and branches, built
> on the earlier 64K layout. They are not yet built through this menu. The
> Kaka game's **browser module** is available now under **WASM →
> wasm-kaka**; native game builds will be offered here only once they have
> been integrated and verified.

**Help: about presets.**
> A preset is a tested starting point for a kind of application. *ready*
> presets fill in the target, built-in features, libraries and a memory
> size that were built and tested together. After loading one you can still
> change anything, including the memory size; the status line then tells
> you whether the result is still a tested combination. *needs
> integration* presets describe applications that exist but cannot yet be
> built through this menu; choosing one only shows its explanation.

### 3.3 Target

```
┌─────────────────────────────── What to build ──────────────────────────────┐
│ The target is the program the build produces.                             │
│                                                                           │
│ * native-cli       the glon command for this computer (Linux, macOS,     │
│                    Windows): runs .glon programs, can have host features  │
│   wasm-standalone  a WebAssembly module for a web page (G1A host)         │
│   wasm-shop        the same module, placed for the shop demo              │
│   wasm-live        the live-translate WebAssembly module                  │
│   wasm-kaka        the Kaka game module (no tasks)                        │
│   help             What is a target?                                      │
└───────────────────────────────────────────────────────────────────────────┘
```

**Help: what is a target?**
> The target is what `make` builds. **native-cli** is the `glon` command you
> run in a terminal: it can include host features such as files and an
> HTTPS server, and can use any memory profile. The **WebAssembly** targets
> are modules that run inside a web browser. Each has a fixed memory size
> (the 64K reference map) and no host features, because the browser page
> provides everything outside Glon. A WebAssembly build needs Emscripten
> 6.0.9 (see Advanced → Dependencies).

### 3.4 Memory size and limits (profile)

Each line is computed once per screen visit (see section 4). Its columns
are: label, memory, code space, task slots, and how *your current
selection* fits.

```
┌──────────────────────────── Memory size and limits ────────────────────────┐
│ A memory profile fixes how big Glon's memory is and how much room there   │
│ is for compiled code, tasks and names.  Choose the smallest one that      │
│ fits what you build.  "Fits" is measured for your current choices.        │
│                                                                           │
│                          memory     code   tasks  your selection         │
│   default        (the target's default: constrained)                      │
│ * constrained    64K      16,384    3      fits, 2,194 free (tested)      │
│   constrained-notask 64K  16,384    0      fits, 2,194 free               │
│   large          1.3M     16,384    3      fits, 2,140 free (tested)      │
│   server         1.6M     17,408    3      fits, 3,164 free               │
│   server-https   auto     20,480    3      fits, 6,236 free               │
│   desktop-256k   256K     17,408    3      fits (provisional profile)     │
│   desktop-1m     1M       17,408    3      fits (provisional profile)     │
│   desktop-4m     4M       17,408    3      fits (provisional profile)     │
│   help           What do these numbers mean?                              │
└───────────────────────────────────────────────────────────────────────────┘
```

A refused profile reads, for example, `NO: needs 394 more code cells` or
`NO: has no task slots (task needs one)`. The wording comes from the
validator's rule and message.

**Help: memory profiles.**
> Glon runs inside a fixed block of memory measured in *cells*; a cell
> holds one value. A profile sets that block's size and how it is divided.
> - **Memory**: the whole block. *64K* is the reference size that every
>   Glon program must work in, including the browser.
> - **Code**: room for compiled code, shared by the libraries and your
>   program's functions.
> - **Tasks**: how many cooperative tasks can run at once (0 means the
>   `task` feature cannot be used).
>
> Larger profiles also allow more global names and symbols. Profiles marked
> *provisional* belong to the desktop (View) line and have not been
> validated for the CLI.
>
> - *constrained*: the default 64K reference map.
> - *constrained-notask*: the same, but gives the task area to the program
>   loader; the G3 HTTPS application needs it.
> - *large*: a big data heap for JSON-heavy work.
> - *server* / *server-https*: application servers. *server-https* has the
>   most code space, which tasks and Glon Worlds need.
>
> Choosing a profile never changes your other choices. If something does not
> fit, the main menu says what to change.

### 3.5 Built-in host features (capabilities)

The checklist becomes a list with a detail page per item. whiptail has no
item help, and a detail page works the same in all three interfaces.

```
┌──────────────────────────── Built-in host features ────────────────────────┐
│ Host features are written in C and compiled into the glon program.  They  │
│ give Glon programs access to the outside world.  Choose an item to read   │
│ about it and to include or remove it.                                     │
│                                                                           │
│   [x] file   Read and write files (asynchronous)     +504 code  supported │
│   [x] http   HTTPS server (CivetWeb + OpenSSL 3)     +504 code  supported │
│   [ ] task   Cooperative tasks                       +2,780     supported │
│   [ ] loop   Loops: loop/while, loop/repeat, range   +778    provisional  │
│   done       Back to the main menu                                        │
│   help       Host features and libraries: what is the difference?         │
└───────────────────────────────────────────────────────────────────────────┘
```

The code cost is that of the libraries the feature loads (`strings-ext` is
shared, so file + http count it once; the total in the main menu is the
validator's).

**Detail page (example: http):**
```
┌──────────────────────────────────── http ──────────────────────────────────┐
│ HTTPS server (CivetWeb + OpenSSL 3)                 status: supported     │
│                                                                           │
│ Compiles a web server into glon.  A Glon program receives each request    │
│ and returns the response; requests are handled one at a time.            │
│                                                                           │
│ Loads the Glon libraries: strings-ext, http (504 code cells).             │
│ Needs on this computer: OpenSSL 3 development files, POSIX threads.       │
│ Platforms: Linux, macOS, Windows.                                         │
│                                                                           │
│ Good to know:                                                             │
│ - Run with --host-bridge native: the source bridge stops the server       │
│   when a field is longer than 511 bytes.                                  │
│ - Experimental: do not expose it to the public internet; there is no      │
│   authentication or production hardening.                                 │
│                                                                           │
│   toggle   Remove http from the build          (now: included)            │
│   back     Back to the feature list                                       │
└───────────────────────────────────────────────────────────────────────────┘
```

**Help: host features and libraries, the difference.**
> **Host features** (capabilities) are **C code compiled into the `glon`
> program**. They decide what the program *can* do: open files, listen for
> HTTPS connections, run tasks. Adding one makes the program larger and may
> need software on your computer, such as OpenSSL, to build it. A feature
> also brings the Glon library that gives Glon programs words to use it.
>
> **Glon libraries** are **Glon source code** (`.glon` files) that the
> interpreter loads and compiles when a program runs. They add words, such
> as JSON parsing, written in Glon itself. They need nothing extra to build,
> but they use the profile's code space.
>
> Example: **http** (a feature) is the web server inside glon; **web** (a
> library) is a set of Glon helpers for forms and HTML that a web
> application may load.
>
> In this menu, **Built-in host features** chooses what is compiled into
> glon (the `MODULES=` of a direct build). **Extra Glon libraries** tells the
> code-space check which additional libraries your application will load. It
> does not change the binary.

### 3.6 Extra Glon libraries

Same list-plus-detail form as 3.5. Only libraries that are neither core nor
brought by a feature are listed (today: `json`, `web`, `strings-ext`).

```
│   [x] json         JSON parse and render                 +1,214 code     │
│   [x] web          HTML escaping and form decoding        +0 code        │
│   [ ] strings-ext  More string words (s/at, s/slice ...)  +504 code      │
│                    (already loaded by file, http or task)                │
```

**Help: libraries.**
> A library listed here is one **your program loads** (for example with
> `do %json.glon`). Ticking it does not put it into the binary. It makes the
> code-space figure include it, so that you learn *before* running whether it
> fits. The core libraries (prelude, binding, strings) are always loaded, and
> a host feature loads its own. A cost of 0 means the library's functions
> use the program-loader area rather than code space.

### 3.7 Code space in detail (on demand)

```
┌──────────────────────────────── Code space ────────────────────────────────┐
│ Glon compiles functions into a fixed code area.  The libraries take part  │
│ of it; the rest is for your program's own functions.                      │
│                                                                           │
│   Code area of server-https                         20,480 cells          │
│   - reserved (base 256 + data-stack reserve 256)       512                │
│   - Glon runtime (this memory map)                  12,945                │
│   - libraries                                        5,559                │
│       prelude 416  binding 67  strings 304  strings-ext 504              │
│       file 0  file-stream 0  http 0  task 2,276  loop 778               │
│       json 1,214  web 0                                                   │
│   = free for your program                            1,464  (7%)         │
│                                                                           │
│ What it means: the selection fits.  Below 256 free cells the check warns  │
│ that it is tight; below 0 the libraries would not load.  These are        │
│ catalogue figures; `make CONFIG=FILE config-check` measures the real      │
│ build, including globals, symbols, sites and loader space.               │
└───────────────────────────────────────────────────────────────────────────┘
```

The main-menu interpretation has three levels, using the validator's
thresholds (`TIGHT_CODE`):
- **fits**: room remains;
- **tight**: below 256 free, a warning;
- **does not fit**: over by N, an error.

The bar uses *used / (capacity − reserved)*. The figures come from the kv
fields added in `52e55100` (`CODE_CAP`, `CODE_RESERVED`, `CODE_RUNTIME`,
`CODE_LIBRARIES`, `CODE_FREE`), and the per-library split from
`LIB_CHAIN` and the catalogue costs.

### 3.8 Advanced

```
│   cflags     C compiler flags ............. (Makefile default)            │
│   deps       Dependencies on this computer ... all found                  │
│   tree       Pinned dependency tree (DEPS) ... none                       │
│   platform   Build for platform ............... this host (linux)         │
│   raw        Show the validator's full output                             │
│   help       About these settings                                         │
```

**Dependencies** shows every host dependency with *found: version* or
*problem + fix*, and the Emscripten pin for WASM targets, as C6 does.

**Help: Advanced.**
> - **C compiler flags (CFLAGS)**: options for the C compiler on a native
>   build. Leave empty for the project default
>   (`-std=c17 -fwrapv -Wall -Wextra -O0 -g`). For a faster binary, the Glon
>   Worlds starter uses `-std=c17 -fwrapv -O2 -g`. WebAssembly targets
>   ignore CFLAGS (their flags are fixed) and the check refuses them.
> - **Dependencies**: software your computer needs in order to build: a C
>   compiler, make, and for some features OpenSSL 3 or Emscripten. Missing
>   ones are listed with the command that installs them.
> - **Pinned dependency tree (DEPS)**: a directory of exact
>   dependency versions (with a MANIFEST) for reproducible server builds.
>   Most users leave it empty.
> - **Platform**: which operating system the configuration is meant for.
>   Empty means this computer. It affects which features are allowed.

### 3.9 Review configuration

```
┌──────────────────────────── Review configuration ──────────────────────────┐
│ STATUS: VALID, SUPPORTED: tested as "verify-base, tag glon-worlds-dev-   │
│ base-1".                                                                  │
│                                                                           │
│ The build produces                                                        │
│   glon            the Glon command for linux (native-cli)                │
│   glon-lib/       the Glon libraries it loads at start                   │
│                                                                           │
│ Memory profile  server-https: code 20,480 cells, 3 task slots,           │
│                 512 globals, 2,048 symbols                                │
│ Compiled in     file    read and write files                             │
│                 http    HTTPS server (CivetWeb + OpenSSL 3.0.13)         │
│                 task    cooperative tasks                                 │
│                 loop    loops (provisional)                               │
│ Loaded at start prelude binding strings strings-ext file file-stream     │
│                 http task loop                                            │
│ Your program    json web (counted in code space; you load them)          │
│ Code space      1,464 cells free of 20,480 (fits)                        │
│ Compiler        cc 13.3.0, CFLAGS -std=c17 -fwrapv -O2 -g                 │
│                                                                           │
│ Known limitations                                                         │
│ - http: experimental; do not expose to the internet; one request at a    │
│   time; use --host-bridge native.                                         │
│ - loop: provisional (TASK-ITER-1).                                        │
│ - file: run with --io-root DIR and --allow-file-read/--allow-file-write. │
│                                                                           │
│ Next   make CONFIG=glon.config config-check config-build                  │
│        (the build writes build/config/<hash>/manifest.glon)              │
└───────────────────────────────────────────────────────────────────────────┘
```

This is a scrolling text box (whiptail `--scrolltext`, dialog `--textbox`,
plain: printed). An unvalidated or invalid selection shows that status, then
the errors and fixes, ahead of everything else.

### 3.10 How this menu works (help)

> Move with the arrow keys and press Enter to choose; Tab moves to the
> buttons, and Esc or *Back* returns. In the plain menu, type a number or a
> name. Nothing is built here: the menu writes your choices to
> `glon.config`, and `make CONFIG=glon.config config-build` builds them. The
> menu never changes a choice by itself. If something cannot work, the main
> menu shows the problem and how to fix it, and you decide. *Start from a
> ready-made configuration* is the easiest way to begin.

## 4. The profile screen's speed (no change to validation)

Measured on WSL `/mnt/d`: one `check` takes about 0.85 s, 47 `awk`
processes, mostly filesystem latency. On the runner's ext4 it is about
0.1 s.

1. **Cache results** under `build/menuconfig/cache/`, keyed by the sha256 of
   the selection text, the profile, the host-check mode and the catalogue
   sha256 (as in `resolved.config`). A cache entry is exactly the
   validator's kv output, so the verdicts are the validator's. Redisplaying
   the main menu, and going back into the profile screen, become instant. A
   catalogue edit invalidates everything.
2. **Sweep the profiles concurrently.** The profile sweep runs the nine
   read-only `check` processes at the same time, at most 4 at once. They are
   small shell processes, not builds, but the limit is kept modest after the
   WSL out-of-memory incident. Expected: about 8 s down to about 2 s
   uncached, and instant cached.
3. **Show capacities first.** The capacity columns come from the profile
   files and show immediately. Only the "your selection" column waits for
   the sweep, and the plain menu prints "checking 9 profiles..." meanwhile.
4. **Later, optional, a separate reviewable step:** the validator reads the
   whole catalogue in one `awk` pass instead of 47. It would be a
   performance-only refactor, proven by the unchanged 99-check verdict table
   and parity. Not part of this refinement.

## 5. Help text storage

Help is documentation, not catalogue data, so the validator never reads it:
- **New:** `config/help/` holds one plain-text file per item:
  `target-native-cli.txt`, `profile-constrained.txt`, `option-http.txt`,
  `library-json.txt`, `dep-openssl3.txt`, and topics such as
  `topic-features-vs-libraries.txt` and `topic-code-space.txt`.
- **Short lines stay where they are**, in each item's `TITLE`/`HELP`.
- **Known limitations** for the Review screen go in a section of each
  option's help file (`Limitations:` lines), so the catalogue's KEY=VALUE
  files are unchanged.

A lint test requires a help file for every target, profile, option, library
and dependency, so new catalogue entries cannot lack help.

**Presets:**
- A *ready* preset is a selection file,
  `config/presets/<group>-<name>.config`. It uses the normal KEY=VALUE keys,
  plus `# title:`, `# group:` and `# help:` comment lines, which the
  validator ignores. It is therefore a working `glon.config`:
  `make CONFIG=config/presets/services-web-server.config config-build`.
- A *needs integration* preset is only a help page,
  `config/help/preset-intent.txt` or `preset-games.txt`, listed in
  `config/presets/PLANNED` (one `group name help-file` line each). There is
  deliberately no `.config` for it, so it cannot be loaded, saved or built
  by accident.

## 6. Tests (all on the Linux runner)

- **Existing:** the menu tests are updated for the new item names; plain
  sessions still accept tags, and old tags remain as aliases where
  practical.
- **Presets:**
  - every *ready* preset checks VALID, SUPPORTED, and loading one through
    the menu and saving gives exactly its keys;
  - after a preset is loaded, the memory profile can be changed alone;
  - choosing a *needs integration* preset (Intent, Games) shows its help,
    leaves the selection byte-identical, and offers no load or save;
  - no `.config` exists for a PLANNED preset, and no option or validated
    combination mentions `intent`.
- **Help coverage:** every catalogue entry has a help file, and every help
  screen opens in plain, stub-whiptail and stub-dialog.
- **Budget screen:** the figures equal the validator's kv, and the
  per-library split adds up.
- **Review:** it lists the compiled-in features, the libraries and the
  limitations of the selection, and an invalid selection shows its errors
  first.
- **Cache:**
  - a cached and an uncached session give identical screens;
  - editing a catalogue file invalidates the cache;
  - the profile sweep's verdicts equal those of nine separate checks.
- **Real whiptail and dialog** (pty): open help, load a starter, save.
- **Unchanged:** the saved file builds with config-check and config-build;
  parity, manifests, WASM validation and frozen S1 are unchanged.

## 7. Suggested commits

1. `config/help/` texts (including preset-intent and preset-games) and the
   help-coverage lint (docs only).
2. `config/presets/`: the ready presets, `PLANNED`, and the preset test.
3. The menu: layout, help, starters, budget screen, Advanced, Review.
4. Cache and concurrent profile sweep, with their tests.
5. CI: the GPK-2 Linux suite (already includes menuconfig-test).

## 8. Questions for review

1. **Presets:** is the grouping in 3.2 right (Minimal, Standard,
   Services, Worlds, Intent, Games, WASM)? Is *Services* the right home for
   the G3 HTTPS app, tasks and large-data presets?
2. **Preset files:** are *ready* presets as new `config/presets/*.config`
   files (the selection format, validated by test) and *needs integration*
   presets as help pages only acceptable, rather than reusing
   `config/samples/` (which also holds invalid examples)?
3. **Intent wording:** is the help text in 3.2.1 accurate for how you
   describe Intent? It is limited to what this branch can state: SDL2,
   cairo, pango and libjpeg, the desktop profiles, and the View makefile.
4. **Capability detail pages:** replace the checklist with a list plus detail
   page per item (works in all three UIs), or keep the checklist and add
   one "explain" screen?
5. **Limitation wording:** the HTTPS warning in 3.5 and 3.9 is taken from
   AGENTS.md ("do not expose to the public internet"). Is that the wording
   you want users to see?
6. **Concurrency:** may the profile sweep run up to 4 `check` processes at
   once, or should it stay sequential with caching only?
